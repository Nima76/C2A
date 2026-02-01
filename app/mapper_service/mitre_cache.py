from __future__ import annotations
import os
import logging
import threading
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from mitreattack.stix20 import MitreAttackData

logger = logging.getLogger(__name__)


@dataclass
class MitreCache:
    attack_data: MitreAttackData
    mitigations_meta: List[Dict[str, Any]]
    techniques_by_mitigation: Dict[str, List[Dict[str, Any]]]
    mitigation_names: List[str]


_CACHE_LOCK = threading.Lock()
_CACHE: Optional[MitreCache] = None


def _build_cache(mitre_attack_data: MitreAttackData) -> MitreCache:
    mitigations = mitre_attack_data.get_mitigations()
    mitigations_meta: list[Dict[str, str]] = []
    techniques_by_mitigation: Dict[str, List[Dict[str, Any]]] = {}
    logger.info(f"Pre-computing MITRE cache for {len(mitigations)} mitigations")

    for mitigation in mitigations:
        mitigations_meta.append({"name": mitigation.name.lower(), "description": getattr(mitigation, "description", "")})
        techniques = mitre_attack_data.get_techniques_mitigated_by_mitigation(mitigation.id)
        mapped: List[Dict[str, Any]] = []
        for technique in techniques:
            obj = technique.get("object") if isinstance(technique, dict) else getattr(technique, "object", technique)
            if obj is None:
                continue
            external_refs = getattr(obj, "external_references", None) or []
            for ref in external_refs:
                tid = getattr(ref, "external_id", None)
                if not tid:
                    continue
                mapped.append(
                    {
                        "tid": tid,
                        "name": getattr(obj, "name", ""),
                        "domain": "ICS",
                        "type": "technique",
                        "source": "attack-stix-data",
                        "reason": f"this technique is mitigated by {getattr(mitigation, 'name', '... Name not found ...')} which is similar to required security control",
                    }
                )
        techniques_by_mitigation[mitigation.name.lower()] = mapped

    mitigation_names = list(techniques_by_mitigation.keys())

    logger.info(f"MITRE cache ready: {len(mitigation_names)} mitigation names")
    return MitreCache(
        attack_data=mitre_attack_data,
        mitigations_meta=mitigations_meta,
        techniques_by_mitigation=techniques_by_mitigation,
        mitigation_names=mitigation_names,
    )


def get_mitre_cache(mitre_attack_data: Optional[MitreAttackData] = None) -> MitreCache:
    global _CACHE
    if _CACHE is not None:
        return _CACHE

    with _CACHE_LOCK:
        if _CACHE is not None:
            return _CACHE

        if mitre_attack_data is None:
            logger.info("Loading MITRE ATT&CK data bundle for cache initialization")
            mitre_attack_data = MitreAttackData(f"{os.path.join(os.path.dirname(__file__), 'data')}/ics-attack.json")

        _CACHE = _build_cache(mitre_attack_data)
        return _CACHE


__all__ = ["MitreCache", "get_mitre_cache"]
