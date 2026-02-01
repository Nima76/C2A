import logging
from typing import Any, Dict, Iterable, List
from rapidfuzz import fuzz, process

from .mitre_cache import get_mitre_cache

logger = logging.getLogger(__name__)


def _normalize_controls(controls: Iterable[Dict[str, Any]]):
    for ctrl in controls:
        if not isinstance(ctrl, dict):
            continue
        name = str(ctrl.get("name", "")).strip().lower()
        if not name:
            continue
        yield ctrl, name


def ATTACK_mapper(controls: List[Dict[str, Any]], threshold: int = 85):
    if not controls:
        return []
    logger.info("getting MITRE ATT&CK cache")
    cache = get_mitre_cache()
    mitigation_names = cache.mitigation_names
    techniques_by_mitigation = cache.techniques_by_mitigation
    logger.info(f"mapping via finding similarities in ATT&CK, upto {threshold}% match")
    for ctrl, normalized_name in _normalize_controls(controls):
        matches = process.extract(
            query=normalized_name,
            choices=mitigation_names,
            scorer=fuzz.token_set_ratio,
            score_cutoff=threshold,
            limit=None,
        )
        if not matches:
            continue

        aggregated: List[Dict[str, Any]] = []
        for mitigation_name, _, _ in matches:
            aggregated.extend(techniques_by_mitigation.get(mitigation_name, []))

        if not aggregated:
            continue

        ctrl["mapped"] = aggregated
        logger.info(f"Control '{ctrl.get('name')}' mapped to {len(aggregated)} techniques")
    return controls