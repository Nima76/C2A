import logging
from typing import Any, Dict, List

from app.common.config import config
from app.common.mongo_utils import get_job, update_job_status
from app.common.mongo_utils import (
    create_or_update_job,
    set_job_ability_details,
    set_job_incompatible_abilities,
    set_job_ability_atomic_order,
    set_job_ability_order,
    set_job_forbidden_atomic_abilities,
)
from .caldera_client import CalderaClient

logger = logging.getLogger(__name__)


def _build_ability_metadata(job: Dict[str, Any], cal: CalderaClient) -> Dict[str, Any]:
    payload = job.get("payload") or {}
    requested_techniques: Dict[str, str] = payload.get("techniques") or {}
    platform = job.get("agent", {}).get("platform", "").lower() or (payload.get("target") or {}).get("os")
    
    caldera_abilities = cal.list_abilities()
    
    # TID -> List[ Ability ]
    caldera_abilities_by_tid: Dict[str, List[Dict[str, Any]]] = {}
    for ab in caldera_abilities:
        tid = ab.get("technique_id")
        if tid:
            if tid not in caldera_abilities_by_tid:
                caldera_abilities_by_tid[tid] = []
            caldera_abilities_by_tid[tid].append(ab)

    ability_details: List[Dict[str, Any]] = []

    for tid in requested_techniques.keys():
        abilities = caldera_abilities_by_tid.get(tid, [])
        
        if not abilities:
            status = "not available"
            ability_details.append({
                "tid": tid,
                "ability_id": "",
                "name": requested_techniques.get(tid, "") or "-",
                "platforms": "unknown",
                "compatible": False,
                "executor": [],
                "status": status,
                })
            continue

        for ab in abilities:
            ab_atomic_id = ab.get("ability_id") or ab.get("id")
            ab_name = ab.get("name")
            ab_description = ab.get("description")
            ab_executors: List = (ab.get("executors") or [])
            ab_platforms = list({exec.get("platform") for exec in ab_executors if exec.get("platform")})

            compatible = False
            if platform and (platform in ab_platforms):
                compatible = True
            else:
                for ex in ab_executors:
                    ex_plat = (ex.get("platform") or "").lower()
                    if platform and platform in ex_plat:
                        compatible = True
                        break

            if compatible:
                status = "available"
            else:
                status = "not compatible"


            ability_details.append({
                "tid": tid,
                "ability_id": ab_atomic_id,
                "name": ab_name if ab_name != "-" else (ab.get("technique_name") or ab.get("name") or tid),
                "platforms": ab_platforms or "unknown",
                "compatible": compatible,
                "executor": ab_executors,
                "status": status,
            })
            

    atomic_order = [
        d["ability_id"] for d in ability_details
        if d["status"] == "available" and d.get("ability_id") and d["ability_id"] != "-"
    ]
    
    return {
        "abilities": ability_details,
        "atomic_order": atomic_order,
    }


def build_metadata(job_id: str) -> None:
    job = get_job(job_id)
    if not job:
        logger.error(f"Job not found: {job_id}")
        return

    cal = CalderaClient()
    meta = _build_ability_metadata(job, cal)
    
    details = meta.get("abilities") or []

    fresh_map = {}
    for d in details:
        key = d.get("ability_id") or d.get("tid")
        if key:
            fresh_map[key] = d

    saved_overview = (job.get("payload") or {}).get("abilities") or []
    final_overview = []
    processed_keys = set()

    if saved_overview:
        for row in saved_overview:
            key = row.get("ability_id") or row.get("tid")
            if key and row.get("deleted"):
                processed_keys.add(key)
                continue
            if key in fresh_map:
                row.update(fresh_map[key])
                final_overview.append(row)
                processed_keys.add(key)
            else:
                processed_keys.add(key)

        for key, item in fresh_map.items():
            if key not in processed_keys:
                final_overview.append(item)
    else:
        final_overview = list(details)

    tids_order = [row.get("tid") for row in final_overview if row.get("tid")]
    
    set_job_ability_details(job_id, final_overview)
    set_job_ability_order(job_id, tids_order)
    
    atomic_order = meta.get("atomic_order") or []
    set_job_ability_atomic_order(job_id, atomic_order)
    
    # forbidden_abilities = meta.get("forbidden_abilities") or []
    # set_job_forbidden_atomic_abilities(job_id, forbidden_abilities)

    logger.info(f"Built metadata for job {job_id}")

def update_adversary_profile(job_id: str) -> None:
    job = get_job(job_id)
    if not job:
        logger.error(f"Job not found: {job_id}")
        return

    cal = CalderaClient()
    friendly_name = job.get("friendly_name") or f"job_{job_id}"
    adversary_name = f"pride_adv_{friendly_name}"
    adversary_desc = f"Auto-generated by PRIDE for job {job_id}"
    adversary_id = (job.get("adversary") or {}).get("adversary_id")


    current = get_job(job_id) or {}
    payload = current.get("payload") or {}
    ability_details = payload.get("abilities") or []
    forbidden_tids = set((payload.get("forbidden_techniques") or []))
    atomic_order = payload.get("ability_order_atomic") or []

    compatible_ids: List[str] = []
    details_by_atomic = {d.get("ability_id"): d for d in ability_details if d.get("ability_id")}
    for atomic_id in atomic_order:
        detail = details_by_atomic.get(atomic_id)
        # skip if technique is forbidden
        if detail and detail.get("technique_id") in forbidden_tids:
            continue
        if detail and detail.get("compatible"):
            compatible_ids.append(atomic_id)

    if not compatible_ids:
        logger.warning(f"Job {job_id} has no compatible ability atomic IDs; adversary will be empty")


    adv = cal.create_or_update_adversary(
        adversary_id=adversary_id,
        name=adversary_name,
        description=adversary_desc,
        ability_ids=compatible_ids,
        objective=job.get("details", {}).get("operation_config", {}).get("objective_id"),
        planner=job.get("details", {}).get("operation_config", {}).get("planner_id"),
        source=job.get("details", {}).get("operation_config", {}).get("source_id"),
        update=True,
    )
    adversary_id = adv.get("adversary_id") or adv.get("id") or adversary_name
    create_or_update_job(job_id, {
        "adversary.ability_ids": compatible_ids,
    })

#
def create_adversary_profile(job_id: str) -> Dict[str, Any]:
    job = get_job(job_id)
    if not job:
        logger.error(f"Job not found in DB: {job_id}")
        return

    approved = job.get("approved", False)
    cal = CalderaClient()

    if not approved:
        # Build metadata only; do not interact with CALDERA operations until approved
        build_metadata(job_id)
        update_job_status(job_id, "awaiting_approval")
        logger.info(f"Job {job_id} metadata built; awaiting approval")
        return

    
    payload = job.get("payload") or {}
    ability_details = payload.get("abilities") or []
    atomic_order = payload.get("ability_order_atomic") or []
    compatible_ids: List[str] = []
    details_by_atomic_id = {d.get("ability_id"): d for d in ability_details if d.get("ability_id")}
    for atomic_id in atomic_order:
        detail = details_by_atomic_id.get(atomic_id)
    
        if detail and detail.get("compatible"):
            compatible_ids.append(atomic_id)

    if not compatible_ids:
        logger.warning(f"Job {job_id} has no compatible ability atomic IDs; adversary will be empty")
        return

    friendly_name = job.get("friendly_name") or f"job_{job_id}"
    adversary_name = f"PRIDE_{friendly_name}"
    job_desc = (job.get("details") or {}).get("notes") or ""
    adversary_desc = f"Auto-generated by PRIDE for job {job_id}. {job_desc}"
    adv = cal.create_or_update_adversary(
        name=adversary_name,
        description=adversary_desc,
        ability_ids=compatible_ids,
        objective=job.get("details", {}).get("operation_config", {}).get("objective_id"),
        planner=job.get("details", {}).get("operation_config", {}).get("planner_id"),
        source=job.get("details", {}).get("operation_config", {}).get("source_id"),
    )
    adversary_id = adv.get("adversary_id") or adv.get("id") or adversary_name
    create_or_update_job(job_id, {
        "adversary.adversary_id": adversary_id,
        "adversary.ability_ids": compatible_ids,
        "adversary.name": adversary_name,
    })

    update_job_status(job_id, "adversary created")
    logger.info(f"Created adversary for job {job_id}.")
    return 


def handle_kafka_message(msg: Dict[str, Any]) -> None:
    job_id = (msg or {}).get("job_id")
    action = (msg or {}).get("action")
    
    if not job_id:
        logger.warning(f"Invalid message for connector: {msg}")
        return

    if action == "build_metadata":
        build_metadata(job_id)
    elif action == "create_adversary":
        create_adversary_profile(job_id)
    elif action == "update_adversary":
        # Ensure status is set so run_job_by_id knows what to do
        # But API already sets status to "adversary update requested"
        update_adversary_profile(job_id)
    else:
        # Default/Legacy behavior
        run_job_by_id(job_id)
