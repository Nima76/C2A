import logging
import os
import json
from typing import Any, Dict, List, Optional
import requests
from app.common.config import config
import uuid

logger = logging.getLogger(__name__)

# Ensure artifact directories land somewhere writable even outside Docker images
def _init_artifact_dir(preferred: str, fallback_name: str) -> str:
    try:
        os.makedirs(preferred, exist_ok=True)
        return preferred
    except OSError as err:
        local = os.path.join(os.getcwd(), fallback_name)
        os.makedirs(local, exist_ok=True)
        logger.warning("LLM artifact dir fallback from %s to %s (%s)", preferred, local, err)
        return local


def _init_artifact_file(preferred: str, fallback_name: str) -> str:
    target_dir = os.path.dirname(preferred) or "."
    try:
        os.makedirs(target_dir, exist_ok=True)
        return preferred
    except OSError as err:
        local = os.path.join(os.getcwd(), fallback_name)
        os.makedirs(os.path.dirname(local) or ".", exist_ok=True)
        logger.warning("LLM artifact file fallback from %s to %s (%s)", preferred, local, err)
        return local


# Where to save raw LLM responses
LLM_DUMP_DIR = _init_artifact_dir(os.getenv("LLM_DUMP_DIR", "/app/llm_dumps"), "llm_dumps")

# Wire logging (strict I/O logging for Ollama)
LLM_COMM_LOG_ENABLED = os.getenv("LLM_COMM_LOG_ENABLED", "true").lower() in ("1", "true", "yes")
LLM_COMM_LOG_FILE = _init_artifact_file(os.getenv("LLM_COMM_LOG_FILE", "/app/llm_comm.txt"), "llm_comm.txt")


_wire_logger = logging.getLogger("ollama_wire")
if LLM_COMM_LOG_ENABLED:
    try:
        # Avoid adding duplicate handlers if module reloaded
        already = any(getattr(h, "_ollama_wire", False) for h in _wire_logger.handlers)
        if not already:
            os.makedirs(os.path.dirname(LLM_COMM_LOG_FILE) or ".", exist_ok=True)
            fh = logging.FileHandler(LLM_COMM_LOG_FILE, encoding="utf-8")
            fh.setLevel(logging.INFO)
            fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
            fh._ollama_wire = True  # mark
            _wire_logger.addHandler(fh)
            _wire_logger.setLevel(logging.INFO)
            _wire_logger.propagate = False
    except Exception as e:
        logger.debug(f"Failed to initialize ollama wire log: {e}")


def llm_enabled() -> bool:
    """Return True if USE_LLM=true (case-insensitive)."""
    return os.getenv("USE_LLM", "false").lower() == "true"

def _call_ollama_chat(messages: List[Dict[str, str]]) -> str:
    
    read_timeout = float(os.getenv("LLM_TIMEOUT", "300"))
    
    payload: Dict[str, Any] = {
        "model": config.llm.model,
        "messages": messages,
        "stream": False,
        "keep_alive": "10m",
        "thinking": True,
        "options": {
            "temperature": 0.0
        }
    }

    url = f"{config.llm.model_url}/api/chat"
    _log_ollama_request(
        url,
        payload,
        headers={"Content-Type": "application/json"},
        stream=False,
        timeout=(5, read_timeout),
    )

    r = requests.post(url, json=payload, timeout=(5, read_timeout))

    # Save raw response for troubleshooting, as with generate
    try:
        fname = f"chat_{uuid.uuid4().hex}.json"
        fpath = os.path.join(LLM_DUMP_DIR, fname)
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(r.text)
        logger.info(f"Saved raw LLM chat response to {fpath}")
    except Exception as dump_err:
        logger.warning(f"Failed to save LLM chat raw response: {dump_err}")

    _log_ollama_response(r)

    if r.status_code != 200:
        logger.error(f"Ollama chat call failed status={r.status_code} body={r.text} url={url} payload_model={config.llm.model}")
    
    r.raise_for_status()
    data = r.json()
    
    msg = data.get("message") or {}
    content = msg.get("content") if isinstance(msg, dict) else None
    
    if not content:
        # Fallbacks for alternative schemas
        content = data.get("response") or data.get("content") or ""
    return str(content or "")

def _log_ollama_request(url: str, payload: Dict[str, Any], *, headers: Optional[Dict[str, str]] = None, stream: bool = False, timeout: Optional[Any] = None) -> None:
    if not LLM_COMM_LOG_ENABLED:
        return
    try:
        headers = headers or {"Content-Type": "application/json"}
        # Pretty-print payload but preserve exact JSON by dumping directly
        _wire_logger.info(
            "REQUEST POST %s | stream=%s | timeout=%s | headers=%s\nPAYLOAD:\n%s",
            url,
            stream,
            timeout,
            headers,
            json.dumps(payload, ensure_ascii=False),
        )
    except Exception as e:
        logger.debug(f"ollama wire request log failed: {e}")

def _log_ollama_response(resp: requests.Response) -> None:
    if not LLM_COMM_LOG_ENABLED:
        return
    try:
        _wire_logger.info(
            "RESPONSE status=%s | headers=%s\nBODY:\n%s",
            resp.status_code,
            dict(resp.headers),
            resp.text,
        )
    except Exception as e:
        logger.debug(f"ollama wire response log failed: {e}")

def _safe_parse_json_array(text: str) -> List[Dict[str, Any]]:

    cleaned = text.strip()
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return []
    snippet = cleaned[start : end + 1]
    try:
        arr = json.loads(snippet)
        if isinstance(arr, list):
            out: List[Dict[str, Any]] = []
            for item in arr:
                if not isinstance(item, dict):
                    continue
                rid = item.get("id")
                text_val = item.get("name") or item.get("id") or "Control"
                desc_val = item.get("description") or text_val
                out.append({
                    "id": str(rid) if rid is not None else "",
                    "name": str(text_val),
                    "description": str(desc_val),
                })
            return out
    except Exception:
        return []


def llm_summarize_context(context_text: str, job_details: Optional[Dict[str, Any]] = None) -> str:
    if not llm_enabled():
        return ""

    ctx = (context_text or "").strip()
    if not ctx:
        return ""

    note = (job_details or {}).get("note") if isinstance(job_details, dict) else None

    system_msg = (
        "You are an industrial control system analyst. "
        "Given an use-case context, produce a concise, structured summary focusing on: "
        "environment, assets, processes, connection between components, and any other relevant operational details mentioned in the context. "
        "The summary should be clear and informative, avoiding any assumptions or interpretations beyond the provided information. "
        "The goal is to create a brief that helps the analyst understand the specific operational environment described."
    )

    user_parts = []
    if note:
        user_parts.append(f"note from use-case provider: {note}\n")
    user_parts.append("Full context text begins below:\n" + ctx)
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": "\n\n".join(user_parts)},
    ]

    try:
        summary = _call_ollama_chat(messages)
        return summary.strip()
    except Exception as e:
        logger.exception(f"LLM-adaptor | context summarization failed: {e}")
        return ""

def llm_extract_requirements(text: str) -> List[Dict[str, Any]]:

    if not llm_enabled():
        return []

    raw = (text or "").strip()
    if not raw:
        return []

    system_msg = (
        "You are an information-security extraction model who is extracting security requirements from compliance standards/directives. "
        "INPUT: a plain text block containing security control statements (e.g., IEC62443 or NIST 800-53). "
        "TASK: Your task is to extract distinct security controls/requirements from provided text controls. "
        "RULES:\n"
        "1. Each item should represent one clear obligation or security control objective. \n"
        "2. Avoid combining multiple requirements into one; split them into separate items. \n"
        "3. Do not invent new requirements or implementation guidance or procedural steps; extract only what is explicitly stated in the text. derive everything from the input text. \n"
        "4. Remove duplicates/near-duplicates and combine highly similar items. merge them into one object and unify descriptions into a single concise sentence. \n"
        "5. Output FORMAT: return **ONLY** a JSON array (no preface, no commentary). Example element format, 'id' (short stable identifier, can be the name in snake_case format - must be unique): 'least_privilege','name' (short title of the requierement): 'Least Privilege','description' (detailed explanation and summary of the item as stated in the input): 'Grant the minimum privileges required for each role and periodically review privileges.' "
        ""
        
    )
    user_msg = (
        f"From the following input text, follow the rules and extract a list of discrete security requirements. \n"
        "Output FORMAT: return **ONLY** a JSON array (no preface, no commentary). Example element format, 'id' (short stable identifier, can be the name in snake_case format - must be unique): 'least_privilege','name' (short title of the requierement,): 'Least Privilege','description' (detailed explanation and summary of the item as stated in the input)"
        "Do not include any extra commentary.\n\n"
        f"INPUT TEXT:\n{raw}"
    )
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]

    try:
        resp = _call_ollama_chat(messages)
        return _safe_parse_json_array(resp)
    except Exception as e:
        logger.exception(f"LLM-adaptor | requirement extraction failed: {e}")
        return []

def llm_select_controls_from_requirements(requirements: List[Dict[str, Any]], context_summary: str) -> List[Dict[str, Any]]:

    if not llm_enabled():
        return []

    ctx_summary = (context_summary or "").strip()
    req_json = json.dumps(requirements, ensure_ascii=False)

    system_msg = (
        "You are a cyber-security industrial control system expert. which should ONLY filter security controls based on operational context given. "
        "you are NOT allowed to modify, edit, or invent new security requirements. only select those that are more directly related to the use-case context. \n"
        "choose security controls that best related to the given operational context. "
    )

    user_lines = [
        f"We are Filtering security controls to be validate against the following operational context.",
    ]
    if ctx_summary:
        user_lines.append("Operational context summary:\n" + ctx_summary)
    user_lines.append("we should filter Security requirements extracted from the standard:")
    user_lines.append(req_json)
    user_lines.append(
        "TASK: From the perspective of provided environment (context summary) and provided security requirements, "
        "output ONLY a JSON array of security control objects including id, name, description. "
        "avoid generic suggestions or generating new requirements. \n"
        "Do not invent new requirements or implementation guidance or procedural steps; just select only what is related to the Operational context summary. \n"
    )

    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": "\n\n".join(user_lines)},
    ]

    try:
        resp = _call_ollama_chat(messages)
        return _safe_parse_json_array(resp)
    except Exception as e:
        logger.exception(f"LLM-adaptor | control selection from requirements failed: {e}")
        return []

def llm_extract_controls(standard_name: Optional[str], text: str) -> List[Dict[str, Any]]:
    
    if not llm_enabled():
        logger.debug("LLM disabled; skipping extraction")
        return []
    std_text = (text or "").strip()
    if not std_text:
        logger.debug("No standard text provided; skipping extraction")
        return []
    
    system_msg = (
        "You are an information-security extraction model. "
        "INPUT: a plain text block containing security control statements (e.g., the IEC62443-style block). \n"
        "TASK: extract distinct security controls from the input text. \n"
        "RULES:\n"
        "1. Parse the input text and identify each distinct security control (merge near-duplicates and combine highly similar controls;). \n"
        "2. For each extracted control produce ONE object with these keys:\n "
        "- id: the exact NIST 800-53 control identifier. If the control maps to a NIST control enhancement, include the enhancement (e.g., IA-2(1)). \n"
        "- name: human-readable control title (short). \n"
        "- description: one concise paragraph that summarizes the control as stated in the input. this description will later use to compare the requirement with mitigations and will be used to evaluate how this requirement can be satisfied. \n"
        "4. remove duplicates — if two input sentences map to the same security control, merge into one object and unify descriptions into a single concise sentence. \n"
        "5. Keep descriptions neutral and derived from the input; do not add new implementation guidance or procedural steps.\n"
        "6. Output requirement: return **ONLY** a JSON array (no preface, no commentary). Example element format:'id': 'AC-6', 'name': 'Least Privilege','description': 'Grant the minimum privileges required for each role and periodically review privileges.' \n"
        "7. If the input contains no mappable controls, output `[]`.\n"
    )

    user_msg = (
        f"From the following input text, follow the rules and extract a list of discrete security controls. \n"
        "Output FORMAT: return **ONLY** a JSON array (no preface, no commentary). Example element format, 'id' (exact NIST 800-53 control identifier, including enhancement if applicable): 'AC-6','name' (short title of the control): 'Least Privilege','description' (detailed explanation and summary of the item as stated in the input): 'Grant the minimum privileges required for each role and periodically review privileges.' "
        "Do not include any extra commentary.\n\n"
        f"INPUT TEXT:\n{std_text}"
    )

    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]

    try: 
        resp = _call_ollama_chat(messages)
        controls = _safe_parse_json_array(resp)
        return controls
    except Exception as e:
        logger.exception(f"LLM-adaptor | LLM extraction failed: {e}")
        return [] 



