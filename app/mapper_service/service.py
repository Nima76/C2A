import logging
from typing import Any, Dict, List, Optional, Set

from app.common.mongo_utils import create_or_update_job, get_job, update_job_status
from .attack_mapping import ATTACK_mapper


logger = logging.getLogger(__name__)

def map_controls(payload: Dict[str, Any]) -> Dict[str, Any]:

    job_id = payload.get("job_id")
    if not job_id:
        logger.warning("Job_id is not provided in payload")
        return {"error": "job_id required"}
    
    job = get_job(job_id)
    controls: List[Dict[str, Dict[str, str]]] = payload.get("controls", {})
    
    if not controls:
        stored_controls = (job.get("payload") or {}).get("controls") or {}
        if isinstance(stored_controls, dict):
            controls = [
                {"id": k, **(v or {})} if isinstance(v, dict) else {"id": k, "name": str(v)}
                for k, v in stored_controls.items()
            ]

    if isinstance(controls, list):
        logger.info(f"Mapper: Mapping {len(controls)} requirements for job {job_id}")
        logger.info("1- Map using ATT&CK stix data and similarities")
        controls = ATTACK_mapper(controls)

    if controls:
        logger.info(f"2- Map using LLM for job {job_id}")
        try:
            from .llm_adapter import llm_enabled, llm_map_requirement_to_techniques
            if llm_enabled():
                controls = llm_map_requirement_to_techniques(controls, relevance_threshold=71)
            else:
                logger.info(f"LLM disabled; skipping LLM mapping for job {job_id}")
        except Exception as exc:
            logger.exception(f"LLM mapping error for job {job_id}: {exc}")
            controls = []
    else:
        logger.info(f"No controls available for LLM augmentation for job {job_id}")
        controls = []

    str_control: Dict[str, Dict[str, Any]] = {}
    if controls and isinstance(controls[0], dict):
        str_control = {
            c.get("id"): {
                "name": c.get("name"),
                "description": c.get("description"),
                "mapped": c.get("mapped", []),
            }
            for c in controls
        }
        if str_control:
            techniques: Dict[str, str] = {}
            
            for item in str_control.values():
                mapped_list = item.get("mapped", [])
                for technique in mapped_list:
                    if technique.get("type") != "technique":
                        continue
                    tid = technique.get("tid")
                    technique_name = technique.get("name")
                    if not tid:
                        continue
                    tid = str(tid).strip()
                    if tid and tid not in techniques:
                        techniques[tid] = technique_name
            
            logger.info(f"LLM mapping produced {len(techniques)} mapped controls for job {job_id}")
            create_or_update_job(job_id, {"payload.controls": str_control})
            create_or_update_job(job_id, {"payload.techniques": techniques})
        update_job_status(job_id, "mapped")
        return {"job_id": job_id, "mapped": len(str_control)}

    logger.warning(f"No controls to map or unsupported shape for job {job_id}")
    update_job_status(job_id, "mapping_failed")
    return {"job_id": job_id, "mapped": 0}