import json
import logging
import os
from typing import Any, Dict, Optional
import uuid

import requests

from app.common.config import config

logger = logging.getLogger(__name__)

# Default dump path for debugging model responses
LLM_DUMP_DIR = os.getenv("LLM_DUMP_DIR", "/app/llm_dumps")
os.makedirs(LLM_DUMP_DIR, exist_ok=True)


def llm_enabled() -> bool:
    return bool(getattr(config, "llm", None) and config.llm.enabled)


def _call_llm(
    *,
    prompt: Optional[str] = None,
    messages: Optional[list[Dict[str, str]]] = None,
    timeout: float = 180.0,
) -> str:
    if messages is None:
        messages = [{"role": "user", "content": prompt or ""}]
    payload = {
        "model": config.llm.model,
        "stream": False,
        "keep_alive": "10m",
        "thinking": False,
        "messages": messages,
    }

    # Save the entire raw HTTP response body to a randomly named file
    resp = requests.post(f"{config.llm.model_url}/api/chat", json=payload, timeout=(5, timeout))
    text = resp.text
    try:
        fname = os.path.join(LLM_DUMP_DIR, f"platform-api-{os.getpid()}.log")
        with open(fname, "a", encoding="utf-8") as f:
            f.write(text + "\n\n")
    except Exception as dump_err:
        logger.debug("Failed to persist LLM raw response: %s", dump_err)
    if resp.status_code != 200:
        logger.error("LLM call failed status=%s body=%r", resp.status_code, text[:4000])
    resp.raise_for_status()
    try:
        data = resp.json()
        message = data.get("message") or {}
        if isinstance(message, dict):
            return message.get("content") or text
        return str(message or text)
    except Exception:
        return text


def parse_llm_json(raw: str) -> Optional[Any]:
    if not raw:
        return None

    text = raw.strip()

    # 1. Try direct JSON parse.
    try:
        return json.loads(text)
    except Exception:
        pass

    # 2. Strip common markdown fences like ```json ... ``` or ``` ...
    if text.startswith("```") and text.endswith("```"):
        # Remove the leading ```lang? and trailing ```
        stripped = text.strip("`\n\r ")
        # After stripping backticks, there may still be a first line like "json"
        lines = stripped.splitlines()
        if len(lines) > 1 and lines[0].lower().startswith("json"):
            candidate = "\n".join(lines[1:])
        else:
            candidate = "\n".join(lines)
        try:
            return json.loads(candidate)
        except Exception:
            text = candidate  # fall through with this as our working text

    # Helper to try parsing a substring as JSON.
    def _try_snippet(s: str) -> Optional[Any]:
        s = s.strip()
        if not s:
            return None
        try:
            return json.loads(s)
        except Exception:
            return None

    # 3. Try to find outermost array: [...].
    start_arr = text.find("[")
    end_arr = text.rfind("]")
    if start_arr != -1 and end_arr != -1 and end_arr > start_arr:
        candidate = text[start_arr : end_arr + 1]
        parsed = _try_snippet(candidate)
        if parsed is not None:
            return parsed

    # 4. Try to find outermost object: {...}.
    start_obj = text.find("{")
    end_obj = text.rfind("}")
    if start_obj != -1 and end_obj != -1 and end_obj > start_obj:
        candidate = text[start_obj : end_obj + 1]
        parsed = _try_snippet(candidate)
        if parsed is not None:
            return parsed

    logger.warning("Failed to extract JSON from LLM output: %r", text[:200])
    return None


def suggest_executor_for_technique(*, tid: str, tname: str, tactic: str, target_platform: str) -> Dict[str, Any]:
    system_content = (
        "You are an expert Red Team Automation Engineer for Industrial Control System (ICS) and CALDERA Profile Developer. "
        "Your goal is to generate a precise, executable adversary emulation command.\n\n"
        
        "### STRICT GUIDELINES:\n"
        "1. Generate a SINGLE, atomic command line string that safely emulates the requested technique on an Industrial Control System (ICS).\n"
        "2. The command must be a 'one-liner' targetting industrial control system assets. not only operation systems\n"
        "3. Do not output any markdown (like ```json), explanations, or conversational text.\n"
        "4. Use CALDERA variable syntax (e.g., #{server.ip}) ONLY if absolutely necessary.\n"
        '5. this technique is from MITRE ATT&CK for ICS framework and sellected based on the security requirements suggested by Standards.\n'
        
        "### OUTPUT FORMAT (JSON ONLY):\n"
        "You must return a single JSON object with this exact schema:\n"
        "{\n"
        '  "executor": "string (e.g., sh for linux and MacOS/Darwin, and psh or cmd for windows)",\n'
        '  "command": "string (the executable command)"\n'
        "}"
    )
    user_content = (
        f"Generate a command for the following technique:\n\n"
        f"- Technique ID: {tid}\n"
        f"- Name: {tname}\n"
        f"- Tactic: {tactic}\n"
        f"- Target Platform: {target_platform}\n"
    )

    read_timeout = float(os.getenv("LLM_TIMEOUT", "300"))
    raw_content = _call_llm(
        messages=[
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ],
        timeout=read_timeout,
    )

    result = parse_llm_json(raw_content)

    # If the model accidentally returned an array, pick the first object.
    if isinstance(result, list) and result:
        first = result[0]
        result = first if isinstance(first, dict) else {}
    elif not isinstance(result, dict):
        result = {}

    return result


def transform_executor_command(*, tid: str, name: str, source_platform: str, target_platform: str, command: str,) -> Dict[str, Any]:
    prompt = (
        "Transform a CALDERA executor command to a new platform. "
        f"Technique: {tid}-{name}. Existing platform: {source_platform}. Target platform: {target_platform}. "
        f"Existing command: ```{command}```. "
        "Return one JSON object with keys: executor (for target), platform (target), command (converted), rationale. "
        "Keep behavior equivalent and safe for ATT&CK emulation. No extra text."
    )
    raw = _call_llm(prompt=prompt)
    parsed = parse_llm_json(raw)

    # Accept either a single JSON object or an array with one object.
    obj: Dict[str, Any]
    if isinstance(parsed, dict):
        obj = parsed
    elif isinstance(parsed, list) and parsed:
        first = parsed[0]
        obj = first if isinstance(first, dict) else {}
    else:
        obj = {}

    if not obj:
        raise ValueError("llm_no_transform")
    if not obj.get("command"):
        raise ValueError("llm_missing_command")
    return obj


def suggest_ability_order(abilities: list[Dict[str, Any]]) -> Dict[str, Any]:
    if not abilities:
        raise ValueError("no_abilities")

    lines = []
    for idx, ab in enumerate(abilities, start=1):
        if ab.get('deleted') or not ab.get('compatible'):
            continue
        aid = ab.get("ability_id") or ab.get("id") or ab.get("tid") or f"item-{idx}"
        name = ab.get("name") or ab.get("technique_name") or ""
        tactic = ab.get("tactic") or ab.get("tactic_name") or ""
        technique = ab.get("technique_id") or ab.get("tid") or ""
        command = ab.get("command") or ""
        lines.append(f"{{id: {aid}; technique: {technique}; tactic: {tactic}; name: {name}; command: {command}}}")
    prompt = (
        "# Role: You are an expert in Industrial Control Systems (ICS) security and the CALDERA framework. You specialize in \"Planner\" logic—organizing distinct adversarial abilities into a logical, executable chain of operations.\n\n"
        "# Objective: Reorder a given list of CALDERA abilities into a chronologically executable sequence.\n"
        "# Ordering Logic (Priority Order)\n"
        "1. **Dependency Satisfaction (Critical):** Analyze the variables inside the `command` (denoted by `#{{variable_name}}`). If Ability B needs a variable that Ability A produces (or discovers), Ability A MUST come before Ability B.\n"
        "2. **ICS Kill Chain:** Follow the standard ICS attack lifecycle:\n"
        "   - Reconnaissance / Discovery (finding devices, reading properties)\n"
        "   - Collection (monitoring values)\n"
        "   - Impact / Manipulation (writing values, changing states)\n"
        "3. **Logical Flow:** Group related protocols together (e.g., finish Modbus tasks before starting BACnet tasks, unless they are dependent).\n"
        "# Output Format\n"
        "Return ONLY a JSON array of the reordered objects. Do not add markdown formatting or conversational filler. your response must began with [ (opening json array) and ends with ] (closing json array). No extra text. NO extra abilities. ONLY refer to existing abilities.\n"
        "Here is the unordered list of abilities. Please analyze the commands and names to determine the correct execution order."
        + "\n["
        + "\n".join(lines)
        + "\n]"
    )
    raw = _call_llm(prompt=prompt)
    parsed = parse_llm_json(raw)
    if not parsed or not isinstance(parsed, list):
        raise ValueError("llm_no_order")
    order = [item.get("id") for item in parsed if isinstance(item, dict) and item.get("id")]
    if not isinstance(order, list) or not order:
        raise ValueError("llm_missing_order")
    clean_order = [str(x) for x in order if isinstance(x, (str, int))]
    if not clean_order:
        raise ValueError("llm_missing_order")
    return {"order": clean_order}

