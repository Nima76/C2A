import os
import logging
from typing import Any, Dict, Optional
from datetime import datetime

from pymongo import MongoClient, ReturnDocument

logger = logging.getLogger(__name__)

MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017")
MONGO_DB = os.getenv("MONGO_DB", "pride")
MONGO_JOBS_COLLECTION = os.getenv("MONGO_JOBS_COLLECTION", "jobs")

_client: Optional[MongoClient] = None


def get_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(MONGO_URI)
    return _client


def get_jobs_collection():
    db = get_client()[MONGO_DB]
    return db[MONGO_JOBS_COLLECTION]


JOB_BASE_SCHEMA = {
    "job_id": None,
    "status": None,
    "approved": False,
    "created_at": None,
    "updated_at": None,
    "context": "",
    "agent": {
        "instruction": "",
        "name": "",
        "paw": "",
        "group": "",
        "executor": "",
        "platform": "",
    },
    "details": {},
    "payload": {
        "target": {"os": ""},
        "controls": [],
        "forbidden_controls": [],
        "techniques": [], # Was ability
        "forbidden_techniques": [], # Was forbidden_ability
        "abilities": [], # Was ability_details + technique_overview
        "incompatible_abilities": [], # Was incompatible_ability
        "ability_order": [],  
        "technique_order": [],  
        "ability_order_atomic": [],  
        "standard": {
            "standard_format": "",
            "standard_name": "",
            "standard_file": "",
        },
    },
    "adversary": {
        "adversary_id": "",
        "name": "",
        "ability_ids": [],
    },
}


def init_job_document(job_id: str, overrides: Dict[str, Any]) -> Dict[str, Any]:
    doc = JOB_BASE_SCHEMA.copy()
    doc["job_id"] = job_id
    doc["status"] = "on_going"
    now = datetime.utcnow().isoformat() + "Z"
    doc["created_at"] = now
    doc["updated_at"] = now
    # Deep merge minimal (shallow for nested dicts)
    for k, v in overrides.items():
        if k in ("agent", "payload", "details") and isinstance(v, dict):
            merged = doc[k].copy()
            merged.update(v)
            doc[k] = merged
        else:
            doc[k] = v
    return doc


def create_or_update_job(job_id: str, partial: Dict[str, Any]) -> Dict[str, Any]:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    partial["updated_at"] = now
    update = {"$set": partial}
    result = coll.find_one_and_update(
        {"job_id": job_id}, update, upsert=True, return_document=ReturnDocument.AFTER
    )
    return result


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    coll = get_jobs_collection()
    return coll.find_one({"job_id": job_id})


def append_lists(job_id: str, payload_updates: Dict[str, Any]) -> Dict[str, Any]:
    coll = get_jobs_collection()
    # For list fields we want to append unique values
    update_ops = {}
    for field, values in payload_updates.items():
        if not isinstance(values, list):
            continue
        # use $addToSet with $each for uniqueness
        update_ops.setdefault("$addToSet", {})[f"payload.{field}"] = {"$each": values}
    if not update_ops:
        return get_job(job_id) or {}
    
    now = datetime.utcnow().isoformat() + "Z"
    update_ops.setdefault("$set", {})["updated_at"] = now
    
    coll.update_one({"job_id": job_id}, update_ops)
    return get_job(job_id) or {}


def update_job_status(job_id: str, status: str) -> None:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"status": status, "updated_at": now}})


def set_job_approval(job_id: str, approved: bool) -> Dict[str, Any]:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"approved": approved, "updated_at": now}})
    return get_job(job_id) or {}


def set_job_ability_order(job_id: str, order: list) -> Dict[str, Any]:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.ability_order": order, "updated_at": now}})
    return get_job(job_id) or {}

def set_job_technique_order(job_id: str, order: list) -> Dict[str, Any]:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.technique_order": order, "updated_at": now}})
    return get_job(job_id) or {}

def set_job_ability_details(job_id: str, details: list) -> Dict[str, Any]:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.abilities": details, "updated_at": now}})
    return get_job(job_id) or {}


def set_job_incompatible_abilities(job_id: str, abilities: list) -> Dict[str, Any]:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.incompatible_abilities": abilities, "updated_at": now}})
    return get_job(job_id) or {}

def set_job_forbidden_abilities(job_id: str, abilities: list) -> Dict[str, Any]:
    """Set forbidden technique IDs for mapping/connector filters."""
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.forbidden_techniques": abilities, "updated_at": now}})
    return get_job(job_id) or {}

def set_job_forbidden_atomic_abilities(job_id: str, atomic_ids: list) -> Dict[str, Any]:
    """Set forbidden atomic ability IDs."""
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.forbidden_abilities": atomic_ids, "updated_at": now}})
    return get_job(job_id) or {}

def set_job_allowed_atomic_abilities(job_id: str, atomic_ids: list) -> Dict[str, Any]:
    """Set allowed atomic ability IDs (overrides forbidden techniques)."""
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.allowed_abilities": atomic_ids, "updated_at": now}})
    return get_job(job_id) or {}


def set_job_ability_atomic_order(job_id: str, order: list) -> Dict[str, Any]:
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.ability_order_atomic": order, "updated_at": now}})
    return get_job(job_id) or {}


def merge_job_controls(job_id: str, new_controls: Dict[str, Any]) -> Dict[str, Any]:
    """Merge user-provided controls (dict keyed by slug/name) into payload.controls.

    Existing keys are overwritten; new keys are added. Assumes payload.controls is a dict.
    """
    coll = get_jobs_collection()
    doc = coll.find_one({"job_id": job_id}) or {}
    payload = doc.get("payload") or {}
    current_controls = payload.get("controls") or {}
    # NIMA
    current_controls = coll.find_one({"job_id": job_id}).get("payload", {}).get("controls", {})

    if isinstance(current_controls, list):
        # Convert list to dict keyed by 'id' or 'name'
        converted = {}
        for item in current_controls:
            if not isinstance(item, dict):
                continue
            key = item.get("id") or item.get("name") or f"control_{len(converted)+1}"
            converted[key] = item
        current_controls = converted
    if not isinstance(current_controls, dict):
        current_controls = {}
    current_controls.update(new_controls or {})
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.controls": current_controls, "updated_at": now}})
    return get_job(job_id) or {}


def set_job_controls(job_id: str, controls: Dict[str, Any]) -> Dict[str, Any]:
    """Overwrite payload.controls with provided dict (used by UI bulk updates)."""
    if not isinstance(controls, dict):
        controls = {}
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.controls": controls, "updated_at": now}})
    return get_job(job_id) or {}


def set_job_forbidden_controls(job_id: str, controls: Dict[str, Any]) -> Dict[str, Any]:
    """Persist controls that were explicitly forbidden by the user."""
    if not isinstance(controls, dict):
        controls = {}
    coll = get_jobs_collection()
    now = datetime.utcnow().isoformat() + "Z"
    coll.update_one({"job_id": job_id}, {"$set": {"payload.forbidden_controls": controls, "updated_at": now}})
    return get_job(job_id) or {}
