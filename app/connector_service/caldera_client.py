import logging
from typing import Any, Dict, List, Optional
import uuid

import requests

from app.common.config import config


logger = logging.getLogger(__name__)


class CalderaClient:
    def __init__(self):
        self.base = (config.caldera.base_url or "").rstrip("/")
        api_key = config.caldera.api_key_red or config.caldera.api_key or ""
        hdrs: Dict[str, str] = {}
        if api_key:
            hdrs = {
                "KEY": api_key,
                "accept": "application/json",
            }
        else:
            logger.warning("CALDERA_API_KEY not configured; requests will likely return 401")
        self.headers = hdrs
        self.verify = config.caldera.verify_ssl


    # ---- Abilities ----
    def list_abilities(self) -> List[Dict[str, Any]]:
        if not self.base:
            return []
        try:
            resp = requests.get(f"{self.base}/api/v2/abilities", headers=self.headers, verify=self.verify, timeout=20)
            if resp.status_code == 401:
                logger.error(
                    "CALDERA returned 401 Unauthorized while listing abilities. "
                    "Verify CALDERA_API_KEY/CALDERA_API_KEY_RED and ensure the token has API access."
                )
            resp.raise_for_status()
            return resp.json() or []
        except Exception:
            logger.exception("Failed to list abilities")
            return []

    def get_ability(self, ability_id: str) -> Optional[Dict[str, Any]]:
        if not self.base:
            return None
        try:
            # Try direct GET by id first
            resp = requests.get(f"{self.base}/api/v2/abilities/{ability_id}", headers=self.headers, verify=self.verify, timeout=20)
            if resp.status_code == 404:
                # fallback to list and filter
                abilities = self.list_abilities()
                for ab in abilities:
                    if (ab.get("ability_id") or ab.get("id")) == ability_id:
                        return ab
                return None
            resp.raise_for_status()
            return resp.json()
        except Exception:
            logger.exception("Failed to get ability by id")
            return None

    def create_ability(self, payload: Dict[str, Any]) -> Optional[str]:
        try:
            resp = requests.post(f"{self.base}/api/v2/abilities", json=payload, headers=self.headers, verify=self.verify, timeout=20)
            resp.raise_for_status()
            data = resp.json() or {}
            return data.get("ability_id") or data.get("id")
        except Exception:
            logger.exception("Failed to create ability")
            return None


    def update_ability_executor_command(self, *, ability_id: str, executor: str, platform: Optional[str], command: str) -> Dict[str, Any]:
        ability = self.get_ability(ability_id)
        if not ability:
            return {"ok": False, "error": "ability_not_found", "ability_id": ability_id}
        executors = ability.get("executors") or []
        updated = False
        for ex in executors:
            if (ex.get("name") or ex.get("executor")) == executor and ex.get("platform") == platform:
                ex["command"] = command
                ex["platform"] = platform
                updated = True
                break
        if not updated:
            entry = {
                "name": executor,
                "command": command,
                "platform": platform,
                "timeout": 60,
                "payloads": [],
                "uploads": [],
                "cleanup": [],
                "parsers": [],
                "variations": [],
                "additional_info": {}
            }
            executors.append(entry)

        patch_payload = {"executors": executors}
        try:
            resp = requests.patch(f"{self.base}/api/v2/abilities/{ability_id}", json=patch_payload, headers=self.headers, verify=self.verify, timeout=20)
            if resp.status_code in (200, 204):
                return {"ok": True, "ability_id": ability_id, "executors": executors}
            
            logger.warning(f"PATCH ability failed: {resp.status_code} {resp.text}")

            # Some CALDERA versions require PUT with full object; try that as a fallback
            ability_full = ability.copy()
            ability_full["executors"] = executors
            
            # Remove read-only fields that might cause 422 on PUT
            for k in ["id", "ability_id", "created", "modified", "access", "buckets"]:
                ability_full.pop(k, None)

            resp2 = requests.put(f"{self.base}/api/v2/abilities/{ability_id}", json=ability_full, headers=self.headers, verify=self.verify, timeout=20)
            if not resp2.ok:
                logger.error(f"PUT ability failed: {resp2.status_code} {resp2.text}")
            resp2.raise_for_status()
            return {"ok": True, "ability_id": ability_id, "executors": executors}
        except Exception as e:
            logger.exception(f"Failed to update ability executors: {e}")
            return {"ok": False, "error": "patch_failed", "ability_id": ability_id}

    # ---- Adversaries ----
    def create_or_update_adversary(
        self,
        *,
        name: str,
        description: str,
        ability_ids: List[str],
        adversary_id: Optional[str] = None,
        objective: Optional[str] = None,
        planner: Optional[str]= None,
        tags: Optional[List[str]] = None,
        source: Optional[str] = None,
        plugin: Optional[str] = None,
        update: bool = False,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "name": name,
            "description": description,
            "atomic_ordering": ability_ids or [],
        }
        if adversary_id:
            payload["adversary_id"] = adversary_id
        if objective:
            if requests.head(f"{self.base}/api/v2/objectives/{objective}", headers=self.headers, verify=self.verify, timeout=20).status_code == 200:
                payload["objective"] = objective
            else:
                logger.info(f"Objective ID '{objective}' not found; attempting lookup by name")
                obj_id = self.get_objective_by_name(objective)
                if obj_id:
                    payload["objective"] = obj_id.get("id")
                else:
                    logger.info(f"Objective '{objective}' not found; using default objective")
                    payload["objective"] = "495a9828-cab1-44dd-a0ca-66e58177d8cc" # this is the defualt objective
        else:
            logger.info("No objective specified; using default objective")
            payload["objective"] = "495a9828-cab1-44dd-a0ca-66e58177d8cc" # this is the defualt objective
        if planner:
            if requests.head(f"{self.base}/api/v2/planners/{planner}", headers=self.headers, verify=self.verify, timeout=20).status_code == 200:
                payload["planner"] = planner
            else:
                logger.info(f"Planner ID '{planner}' not found; attempting lookup by name")
                plnr_id = self.get_planner_by_name(planner)
                if plnr_id:
                    payload["planner"] = plnr_id.get("id")
                else:
                    logger.info(f"Planner '{planner}' not found; using default planner")
                    payload["planner"] = "aaa7c857-37a0-4c4a-85f7-4e9f7f30e31a" # this is the defualt planner
        else:
            logger.info("No planner specified; using default planner")
            payload["planner"] = "aaa7c857-37a0-4c4a-85f7-4e9f7f30e31a" # this is the defualt planner
        if source:
            if requests.head(f"{self.base}/api/v2/sources/{source}", headers=self.headers, verify=self.verify, timeout=20).status_code == 200:
                payload["source"] = source
            else:
                logger.info(f"Source ID '{source}' not found; attempting lookup by name")
                src_id = self.get_source_by_name(source)
                if src_id:
                    payload["source"] = src_id.get("id")
                else:
                    logger.info(f"Source '{source}' not found; using default source")
                    payload["source"] = "ed32b9c3-9593-4c33-b0db-e2007315096b"  # default basic source ID
        else:
            logger.info("No source specified; using default source")
            payload["source"] = "ed32b9c3-9593-4c33-b0db-e2007315096b"  # default basic source ID
        if tags:
            payload["tags"] = tags
        if plugin:
            payload["plugin"] = plugin
        
        try:
            if update:
                resp = requests.put(f"{self.base}/api/v2/adversaries/{adversary_id}", json=payload, headers=self.headers, verify=self.verify, timeout=20)
            else:
                resp = requests.post(f"{self.base}/api/v2/adversaries", json=payload, headers=self.headers, verify=self.verify, timeout=20)
            resp.raise_for_status()
            logger.info(f"{'created' if not update else 'updated'} adversary '{name}' with ID {resp.json().get('adversary_id')}")
            return resp.json()
        except Exception:
            logger.exception("Failed to create/update adversary")
            return {"id": adversary_id or name}

    # ---- Catalog: planners & sources ----
    def list_planners(self) -> List[Dict[str, Any]]:
        if not self.base:
            return []
        try:
            resp = requests.get(f"{self.base}/api/v2/planners", headers=self.headers, verify=self.verify, timeout=15)
            resp.raise_for_status()
            items = resp.json() or []
            # normalize fields
            out: List[Dict[str, Any]] = []
            for p in items:
                out.append({
                    "id": p.get("id") or p.get("planner_id") or p.get("_id"),
                    "name": p.get("name"),
                    "description": p.get("description") or "",
                })
            return out
        except Exception:
            logger.exception("Failed to list planners")
            return []

    def list_sources(self) -> List[Dict[str, Any]]:
        if not self.base:
            return []
        try:
            resp = requests.get(f"{self.base}/api/v2/sources", headers=self.headers, verify=self.verify, timeout=15)
            resp.raise_for_status()
            items = resp.json() or []
            out: List[Dict[str, Any]] = []
            for s in items:
                out.append({
                    "id": s.get("id") or s.get("source_id") or s.get("_id"),
                    "name": s.get("name"),
                    "description": s.get("description") or "",
                })
            return out
        except Exception:
            logger.exception("Failed to list sources")
            return []

    # ---- Objectives ----
    def get_objective_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        if not self.base:
            logger.warning("CALDERA_BASE_URL not set; cannot get objectives")
            return None
        try:
            resp = requests.get(f"{self.base}/api/v2/objectives", headers=self.headers, verify=self.verify, timeout=10)
            resp.raise_for_status()
            objectives = resp.json() or []
            for obj in objectives:
                if (obj.get("name") or "").lower() == name.lower():
                    logger.info(f"Found objective '{name}' with ID {obj.get('id')}")
                    return obj
            logger.info(f"Objective '{name}' not found in CALDERA")
            return None
        except Exception:
            logger.exception("Failed to get objectives")
            return None

    def get_planner_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        if not self.base:
            logger.warning("CALDERA_BASE_URL not set; cannot get planners")
            return None
        try:
            resp = requests.get(f"{self.base}/api/v2/planners", headers=self.headers, verify=self.verify, timeout=10)
            resp.raise_for_status()
            planners = resp.json() or []
            for plnr in planners:
                if (plnr.get("name") or "").lower() == name.lower():
                    logger.info(f"Found planner '{name}' with ID {plnr.get('id')}")
                    return plnr
            logger.info(f"Planner '{name}' not found in CALDERA")
            return None
        except Exception:
            logger.exception("Failed to get planners")
            return None

    def get_source_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        if not self.base:
            logger.warning("CALDERA_BASE_URL not set; cannot get sources")
            return None
        try:
            resp = requests.get(f"{self.base}/api/v2/sources", headers=self.headers, verify=self.verify, timeout=10)
            resp.raise_for_status()
            sources = resp.json() or []
            for src in sources:
                if (src.get("name") or "").lower() == name.lower():
                    logger.info(f"Found source '{name}' with ID {src.get('id')}")
                    return src
            logger.info(f"Source '{name}' not found in CALDERA")
            return None
        except Exception:
            logger.exception("Failed to get sources")
            return None
    def list_objectives(self) -> List[Dict[str, Any]]:
        if not self.base:
            return []
        try:
            resp = requests.get(f"{self.base}/api/v2/objectives", headers=self.headers, verify=self.verify, timeout=15)
            resp.raise_for_status()
            items = resp.json() or []
            out: List[Dict[str, Any]] = []
            for o in items:
                out.append({
                    "id": o.get("id") or o.get("objective_id") or o.get("_id"),
                    "name": o.get("name"),
                    "description": o.get("description") or "",
                })
            return out
        except Exception:
            logger.exception("Failed to list objectives")
            return []
