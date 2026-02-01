import logging
import os
import json
from typing import Any, Dict, List, Optional, Tuple

try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None

from app.common.mongo_utils import get_job, update_job_status, create_or_update_job

logger = logging.getLogger(__name__)


DEFAULT_CONTROLS_FILE = os.path.join(os.path.dirname(__file__), "controls.json")


def _load_default_controls(path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load default controls from a JSON file. Accepts either a list or an object with 'controls'."""
    file_path = path or DEFAULT_CONTROLS_FILE
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("controls"), list):
            return data["controls"]
        if isinstance(data, list):
            return data
        logger.warning("controls.json has unexpected format; expected list or {controls: [...]}.")
    except FileNotFoundError:
        logger.warning(f"Default controls file not found at {file_path}; falling back to minimal default.")
    except Exception as e:
        logger.exception(f"Failed to load default controls from {file_path}: {e}")
    # Minimal safe fallback
    return [
        {
            "id": "ctrl-default",
            "key": "basic_network_discovery",
            "name": "Basic Network Discovery",
            "description": "Perform basic host/service discovery per ATT&CK Discovery tactics.",
            "category": "network",
        }
    ]


def _extract_text_from_pdf(content: Any) -> Optional[str]:
    """Try to extract text from a PDF given by a filesystem path. Returns None if not possible."""
    if not isinstance(content, str):
        return None
    pdf_path = content
    if fitz is None:
        logger.warning("PyMuPDF not installed; cannot parse PDF. Install PyMuPDF to enable PDF parsing.")
        return None
    if not os.path.exists(pdf_path):
        logger.warning(f"PDF file path does not exist: {pdf_path}")
        return None
    try:
        text_chunks: List[str] = []
        with fitz.open(pdf_path) as doc:  # type: ignore
            for page in doc:
                text_chunks.append(page.get_text())
        return "\n".join(text_chunks)
    except Exception as e:
        logger.exception(f"Error extracting text from PDF {pdf_path}: {e}")
        return None


def _read_file_safely(path: str) -> Tuple[str, Optional[str]]:
    """Read file contents and infer format: returns (text, format). format is one of txt|json|yaml|pdf|unknown."""
    if not path or not os.path.exists(path):
        logger.warning(f"File path does not exist: {path}")
        return "", None
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".txt", ".md", ".rst"):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read(), "txt"
        if ext == ".json":
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read(), "json"
        if ext in (".yml", ".yaml"):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read(), "yaml"
        if ext == ".pdf":
            # We'll load text via _extract_text_from_pdf separately
            return path, "pdf"
        # default treat as text
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read(), "txt"
    except Exception as e:
        logger.exception(f"Failed reading file {path}: {e}")
        return "", None


def parse_standard(payload: Dict[str, Any]) -> Dict[str, Any]:
    job_id = payload.get("job_id")    
    job = get_job(job_id) or {}
    std = ((job.get("payload") or {}).get("standard") or {})
    std_path = std.get("standard_file") or ""
    std_name = std.get("standard_name") or None

    raw_text = ""
    fmt: Optional[str] = None
    if std_path:
        content, fmt = _read_file_safely(std_path)
        if fmt == "pdf":
            raw_text = _extract_text_from_pdf(content) or ""
        elif fmt == "json":
            try:
                data = json.loads(content)
                reqs = data.get("requirements") if isinstance(data, dict) else None
                if isinstance(reqs, list):
                    raw_text = "\n".join([(r.get("text") or r.get("description") or r.get("name") or "") for r in reqs])
                else:
                    raw_text = content
            except Exception:
                raw_text = content
        else:
            raw_text = content or ""
    else:
        logger.warning(f"No standard_file path provided in job {job_id} payload.")

    # Multi-step flow: summarize context -> extract requirements -> select controls
    controls: List[Any] = []
    try:
        from .llm_adapter import (
            llm_enabled,
            llm_extract_controls,
            llm_summarize_context,
            llm_extract_requirements,
            llm_select_controls_from_requirements,
        )
        
        logger.info(f"Parser: starting LLM flow for job {job_id}" )
        if llm_enabled() and raw_text:
            payload_doc = job.get("payload") or {}
            context_text = str(job.get("context") or "")
            details = job.get("details") or {}

            context_summary = ""
            try:
                if context_text.strip():
                    logger.info(f"Parser: 1- summarizing job context for job {job_id}")
                    context_summary = llm_summarize_context(context_text, details)
            except Exception as e:
                logger.exception(f"LLM context summarization error: {e}")
            
            try:
                logger.info(f"Parser: 2- Extracting requirements from standard for job {job_id}")
                requirements = llm_extract_requirements(raw_text)
            except Exception as e:
                logger.exception(f"LLM requirement extraction error: {e}")
                requirements = []
            
            if requirements:
                logger.info(f"Parser: 3- Selecting controls from {len(requirements)} requirements for job {job_id}")
                llm_controls = llm_select_controls_from_requirements(requirements, context_summary)
            else:
                # Fallback to legacy single-step extraction if requirement step failed
                logger.warning(f"Parser: Falling back to direct control extraction")
                llm_controls = llm_extract_controls(std_name, raw_text)

            if llm_controls:
                controls = llm_controls
        else:
            logger.info("Parser: LLM is disabled or no raw text available; skipping LLM extraction.")
    except Exception as e:
        logger.exception(f"LLM extraction error: {e}")

    # Fallback if LLM gives nothing
    if not controls:
        logger.warning("LLM returned no controls; loading default controls.")
        controls = _load_default_controls()

    # If controls are objects, also derive string keys for DB payload.controls
    str_controls: Dict[str, Dict[str, str]] = {}
    if controls and isinstance(controls[0], dict):
        str_controls = {c.get("id"):{"name":c.get("name"),"description":c.get("description")} for c in controls}

    elif controls and isinstance(controls[0], str):
        str_controls = controls

    if str_controls:
        create_or_update_job(job_id, {"payload.controls": str_controls})
        update_job_status(job_id, "parsed")
        logger.info(f"Parsed {len(str_controls or controls)} controls for job {job_id}")
        return True
    else: 
        logger.warning(f"No valid controls extracted for job {job_id}")
        return {}