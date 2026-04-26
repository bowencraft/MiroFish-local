from __future__ import annotations

from .alias_resolution import _normalize_name, build_entity_lookup, resolve_entity_aliases
from .relation_schema import allowed_relation_names, dynamic_edge_types_for, normalize_relation_type


def merge_candidate_payloads(local_payload: dict, llm_payload: dict | None, *, ontology: dict, profile) -> dict:
    llm_payload = llm_payload or {"entities": [], "events": [], "relation_candidates": []}
    merged_entities = resolve_entity_aliases(
        [*(local_payload.get("entities") or []), *(llm_payload.get("entities") or [])],
        profile=profile,
    )
    merged_events = _dedupe_entities([*(local_payload.get("events") or []), *(llm_payload.get("events") or [])])
    lookup = build_entity_lookup([*merged_entities, *merged_events])
    relation_candidates = _merge_relation_candidates(
        [*(local_payload.get("relation_candidates") or []), *(llm_payload.get("relation_candidates") or [])],
        lookup=lookup,
        ontology=ontology,
        profile=profile,
    )
    relation_types = {candidate["relation_type"] for candidate in relation_candidates}
    return {
        "entities": merged_entities,
        "events": merged_events,
        "relation_candidates": relation_candidates,
        "dynamic_edge_types": dynamic_edge_types_for(relation_types, ontology, profile=profile),
        "relations": [],
    }


def _dedupe_entities(entities: list[dict]) -> list[dict]:
    seen: dict[tuple[str, str], dict] = {}
    for entity in entities:
        entity_type = str(entity.get("entity_type", "entity")).lower()
        key = (entity_type, str(entity.get("name", "")).strip())
        if key not in seen:
            seen[key] = {
                "id": entity.get("id") or f"{entity_type}:{key[1]}",
                "name": key[1],
                "entity_type": entity_type,
                "aliases": list(entity.get("aliases", []) or []),
            }
    return list(seen.values())


def _merge_relation_candidates(candidates: list[dict], *, lookup: dict[str, str], ontology: dict, profile) -> list[dict]:
    allowed = allowed_relation_names(ontology, profile=profile)
    merged: dict[tuple[str, str, str], dict] = {}
    for candidate in candidates:
        relation_type = normalize_relation_type(candidate.get("relation_type"), profile=profile)
        if allowed and relation_type not in allowed:
            continue
        source = _resolve_candidate_endpoint(candidate, "source", lookup)
        target = _resolve_candidate_endpoint(candidate, "target", lookup)
        if source is None or target is None or source == target or not relation_type:
            continue
        key = (source, target, relation_type)
        normalized = {
            "source": source,
            "target": target,
            "source_name": candidate.get("source_name", ""),
            "target_name": candidate.get("target_name", ""),
            "relation_type": relation_type,
            "evidence_text": candidate.get("evidence_text", ""),
        }
        current = merged.get(key)
        if current is None or _is_stronger(normalized, current):
            merged[key] = normalized
    return _suppress_redundant_related(list(merged.values()))


def _resolve_candidate_endpoint(candidate: dict, endpoint: str, lookup: dict[str, str]) -> str | None:
    raw_id = candidate.get(endpoint)
    if raw_id and raw_id in lookup:
        return lookup[raw_id]
    raw_name = _normalize_name(str(candidate.get(f"{endpoint}_name", "")))
    if raw_name and raw_name in lookup:
        return lookup[raw_name]
    return None


def _is_stronger(new_candidate: dict, old_candidate: dict) -> bool:
    if old_candidate["relation_type"] == "RELATED_TO" and new_candidate["relation_type"] != "RELATED_TO":
        return True
    if len(new_candidate.get("evidence_text", "")) < len(old_candidate.get("evidence_text", "")):
        return True
    return False


def _suppress_redundant_related(candidates: list[dict]) -> list[dict]:
    specific_pairs = {
        (candidate["source"], candidate["target"])
        for candidate in candidates
        if candidate["relation_type"] != "RELATED_TO"
    }
    return [
        candidate
        for candidate in candidates
        if candidate["relation_type"] != "RELATED_TO" or (candidate["source"], candidate["target"]) not in specific_pairs
    ]
