import logging
import os
import json
from typing import Any, Dict, List, Optional
import requests
from app.common.config import config
import uuid
from .mitre_cache import get_mitre_cache


logger = logging.getLogger(__name__)

LLM_DUMP_DIR = os.getenv("LLM_DUMP_DIR", "/app/llm_dumps")
os.makedirs(LLM_DUMP_DIR, exist_ok=True)

def llm_enabled() -> bool:
    return config.llm.enabled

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

def parse_llm_json(raw: str) -> Optional[Any]:
    if not raw:
        return None

    text = raw.strip()

    try:
        return json.loads(text)
    except Exception:
        pass

    if text.startswith("```") and text.endswith("```"):
        stripped = text.strip("`\n\r ")
        lines = stripped.splitlines()
        if len(lines) > 1 and lines[0].lower().startswith("json"):
            candidate = "\n".join(lines[1:])
        else:
            candidate = "\n".join(lines)
        try:
            return json.loads(candidate)
        except Exception:
            text = candidate

    def _try_snippet(s: str) -> Optional[Any]:
        s = s.strip()
        if not s:
            return None
        try:
            return json.loads(s)
        except Exception:
            return None

    start_obj = text.find("{")
    end_obj = text.rfind("}")
    if start_obj != -1 and end_obj != -1 and end_obj > start_obj:
        candidate = text[start_obj : end_obj + 1]
        parsed = _try_snippet(candidate)
        if parsed is not None:
            return parsed
        
    start_arr = text.find("[")
    end_arr = text.rfind("]")
    if start_arr != -1 and end_arr != -1 and end_arr > start_arr:
        candidate = text[start_arr : end_arr + 1]
        parsed = _try_snippet(candidate)
        if parsed is not None:
            return parsed

    logger.warning("Failed to extract JSON from LLM output: %r", text[:200])
    return None

def evaluate_mitigation_relevance(security_requirement_name: str, security_requirement_description: str, mitigation_name: str, mitigation_description: str):

    system_prompt = """
        You are a cybersecurity expert specialized in Industrial Control Systems (ICS), and MITRE ATT&CK mitigations.

        Your task is to evaluate whether a given MITRE ATT&CK mitigation
        meaningfully supports a given cyber-physical security requirement.

        Evaluation principles:
        - Compare intent, security objective, and technical effect
        - Do not relay on wording similarity
        - Do not assume compliance unless the mitigation directly or partially enforces the security requirement
        - Each evaluation is independent; do NOT compare with previous cases

        Scoring rules (0–100):
        - 0–20: Unrelated
        - 21–40: Weak or indirect relevance
        - 41–60: Partial support
        - 61–80: Strongly related
        - 81–100: Directly or near-directly related

        You must justify the score with concrete, standard-aware reasoning.

        Output MUST BE VALID JSON and follow this exact schema:

        {
        "relevance_score": integer, // 0 to 100
        "relevance_level": string,
        "reasoning": [string],
        "alignment_type": string // one of: "Directly", "Partially", "Indirectly", "weakly", "Not at all"
        }

        Do not add extra fields or commentary. strt and end with curly braces { }.
        """.strip()

    payload = {
        "security_requirement": {
            "name": security_requirement_name,
            "description": security_requirement_description
        },
        "mitigation": {
            "name": mitigation_name,
            "description": mitigation_description,
        },
        "task": "Evaluate relevance of the mitigation to the security requirement."
    }
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(payload)}
    ]

    raw_content = _call_ollama_chat(messages)
    result = parse_llm_json(raw_content)

    if not isinstance(result, dict):
        raise ValueError(f"LLM returned non-JSON or unexpected output:\n{raw_content}")
    return result

def llm_map_requirement_to_techniques(controls: Optional[Dict[str, Dict[str, str]]], relevance_threshold: int = 71) -> List[Dict[str, Any]]:
    if not llm_enabled():
        logger.debug("LLM disabled; skipping mitigation evaluation")
        return []
    
    cache = get_mitre_cache()
    mitigations_meta = cache.mitigations_meta
    techniques_by_mitigation = cache.techniques_by_mitigation
    
    for ctrl in controls:
        # if ctrl.get("mapped"):
        logger.info(f"Control {ctrl.get('name')} has {len(ctrl.get('mapped'))} techniques; processing ...")
        candidates = []
        requirement_name = ctrl.get("name", "")
        requirement_description = ctrl.get("description", "")
        for mitigation in mitigations_meta:
            mitigation_name = mitigation.get("name")
            mitigation_description = mitigation.get("description")
            try:
                result = evaluate_mitigation_relevance(security_requirement_name=requirement_name, security_requirement_description=requirement_description, mitigation_name=mitigation_name, mitigation_description=mitigation_description)
                if result.get("relevance_score") == "fifty": #Usual LLM mistake
                    result["relevance_score"] = 50
                relevance_score = int(result.get("relevance_score", 0))
                if relevance_score >= relevance_threshold:
                    techniques = techniques_by_mitigation.get(mitigation_name.lower(), [])
                    for technique in techniques:
                        reason = ""
                        for s in result.get("reasoning", []):
                            reason += s + " "
                        tname = technique["name"]
                        technique["reason"] = f"This security requirement is {result.get('alignment_type', '')} ({relevance_score}%) mitigated by '{mitigation_name}' (MITRE ATT&CK mitigation).\n\n {requirement_name} -> {mitigation_name} -> {tname} \n\n Reasoning: {reason}."
                        technique["source"] = "AI-assisted mapping"
                        candidates.append(technique)
            except Exception as e:
                logger.exception(f"Mitigation relevance evaluation failed: {e}")
                continue
        
        seen_tids = set()
        unique_aggregated = []
        for technique in candidates:
            tid = technique.get("tid")
            if tid and tid not in seen_tids:
                seen_tids.add(tid)
                unique_aggregated.append(technique)
            else:
                continue
        ctrl.setdefault("mapped", []).extend(unique_aggregated)
        # else:            
        #     logger.info(f"Control {ctrl.get('name')} has no techniques; skipping ...")
        #     continue
                    
    return controls

