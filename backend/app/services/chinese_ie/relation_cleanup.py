from __future__ import annotations

import hashlib
import re
from collections import defaultdict

from .alias_resolution import build_entity_lookup


def _stable_id(prefix: str, raw_value: str) -> str:
    digest = hashlib.sha1(raw_value.encode("utf-8")).hexdigest()[:12]
    return f"{prefix}_{digest}"


def _edge_specs(ontology: dict) -> dict[str, list[tuple[str | None, str | None]]]:
    mapping: dict[str, list[tuple[str | None, str | None]]] = defaultdict(list)
    for edge_type in [*list(ontology.get("edge_types", [])), *list(ontology.get("dynamic_edge_types", []))]:
        relation_name = edge_type.get("name")
        if not relation_name:
            continue
        mapping[relation_name].append(
            (
                edge_type.get("source_entity_type"),
                edge_type.get("target_entity_type"),
            )
        )
    return mapping


def _matches_edge_type(specs: list[tuple[str | None, str | None]], source_type: str, target_type: str) -> bool:
    for expected_source, expected_target in specs:
        if expected_source and expected_source != source_type:
            continue
        if expected_target and expected_target != target_type:
            continue
        return True
    return False


def _split_sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"[。！？\n]+", text) if part.strip()]


def _event_focus(event_name: str) -> str:
    lowered = event_name.strip()
    for token in ("仪式", "战争", "战斗", "决斗", "婚礼", "手术", "出征", "火灾", "流放", "迫害"):
        if token in lowered:
            return token
    return lowered


def _ensure_title_entities(text: str, ontology: dict, entities_by_id: dict[str, dict]) -> None:
    entity_types = {str(item.get("name", "")).lower() for item in ontology.get("entity_types", [])}
    if "title" not in entity_types:
        return
    for match in re.findall(r"([\u4e00-\u9fffA-Za-z·]{2,20}头衔)", text):
        title_name = match.strip()
        entities_by_id.setdefault(
            f"title:{title_name}",
            {
                "id": f"title:{title_name}",
                "name": title_name,
                "entity_type": "title",
                "aliases": [],
            },
        )
    for match in re.findall(r"[\u4e00-\u9fffA-Za-z·]{2,16}(子爵|伯爵|侯爵|公爵|皇帝|国王|王后|骑士|领主|中尉)", text):
        title_name = match.strip()
        entities_by_id.setdefault(
            f"title:{title_name}",
            {
                "id": f"title:{title_name}",
                "name": title_name,
                "entity_type": "title",
                "aliases": [],
            },
        )


def _dedupe_relations(relations: list[dict]) -> list[dict]:
    seen = set()
    cleaned = []
    for relation in relations:
        key = (relation["source"], relation["target"], relation["relation_type"], relation.get("fact", ""))
        if key in seen:
            continue
        seen.add(key)
        relation.setdefault(
            "edge_id",
            _stable_id("edge", f"{relation['source']}:{relation['target']}:{relation['relation_type']}:{relation.get('fact', '')}"),
        )
        cleaned.append(relation)
    return cleaned


def _suppress_redundant_related(relations: list[dict]) -> list[dict]:
    specific_pairs = {
        (relation["source"], relation["target"])
        for relation in relations
        if relation.get("relation_type") != "RELATED_TO"
    }
    return [
        relation
        for relation in relations
        if relation.get("relation_type") != "RELATED_TO" or (relation["source"], relation["target"]) not in specific_pairs
    ]


def build_clean_payload(text: str, ontology: dict, payload: dict) -> dict:
    entities = list(payload.get("entities", []) or [])
    events = list(payload.get("events", []) or [])
    relation_candidates = list(payload.get("relation_candidates", []) or [])
    allowed_entity_types = {str(item.get("name", "")).lower() for item in ontology.get("entity_types", [])}
    entities_by_id = {
        entity["id"]: dict(entity)
        for entity in entities
        if not allowed_entity_types or str(entity.get("entity_type", "entity")).lower() in allowed_entity_types
    }
    _ensure_title_entities(text, ontology, entities_by_id)
    event_by_id = {
        event["id"]: dict(event)
        for event in events
        if not allowed_entity_types or str(event.get("entity_type", "event")).lower() in allowed_entity_types
    }
    effective_ontology = dict(ontology)
    effective_ontology["dynamic_edge_types"] = list(payload.get("dynamic_edge_types", []) or [])
    edge_type_specs = _edge_specs(effective_ontology)
    entity_lookup = build_entity_lookup([*entities_by_id.values(), *event_by_id.values()])

    relations: list[dict] = []
    for candidate in relation_candidates:
        source_id = entity_lookup.get(str(candidate.get("source", "")), str(candidate.get("source", "")))
        target_id = entity_lookup.get(str(candidate.get("target", "")), str(candidate.get("target", "")))
        source = entities_by_id.get(source_id) or event_by_id.get(source_id)
        target = entities_by_id.get(target_id) or event_by_id.get(target_id)
        relation_type = candidate.get("relation_type")
        if source is None or target is None or not relation_type:
            continue
        specs = edge_type_specs.get(relation_type, [])
        if not specs or not _matches_edge_type(specs, source.get("entity_type", "entity"), target.get("entity_type", "entity")):
            continue
        relations.append(
            {
                "source": source["id"],
                "target": target["id"],
                "relation_type": relation_type,
                "fact": candidate.get("evidence_text", text),
                "evidence_text": candidate.get("evidence_text", text),
            }
        )

    person_entities = [entity for entity in entities_by_id.values() if entity.get("entity_type") == "person"]
    title_entities = [entity for entity in entities_by_id.values() if entity.get("entity_type") == "title"]
    event_entities = list(event_by_id.values())

    sentences = _split_sentences(text)

    if "INHERITS" in edge_type_specs and title_entities:
        for sentence in sentences:
            if "继承" not in sentence:
                continue
            source = next((entity for entity in person_entities if entity["name"] in sentence.split("继承", 1)[0]), None)
            target = next((entity for entity in title_entities if entity["name"] in sentence), None)
            if source is None or target is None:
                continue
            if _matches_edge_type(edge_type_specs["INHERITS"], source["entity_type"], target["entity_type"]):
                relations.append(
                    {
                        "source": source["id"],
                        "target": target["id"],
                        "relation_type": "INHERITS",
                        "fact": sentence,
                        "evidence_text": sentence,
                    }
                )

    if "PARTICIPATES_IN" in edge_type_specs:
        for sentence in sentences:
            people = [entity for entity in person_entities if entity["name"] in sentence]
            mentioned_events = [event for event in event_entities if _event_focus(event["name"]) in sentence or event["name"] in sentence]
            if not people or not mentioned_events:
                continue
            for person in people[:2]:
                for event in mentioned_events[:2]:
                    if _matches_edge_type(edge_type_specs["PARTICIPATES_IN"], person["entity_type"], event["entity_type"]):
                        relations.append(
                            {
                                "source": person["id"],
                                "target": event["id"],
                                "relation_type": "PARTICIPATES_IN",
                                "fact": sentence,
                                "evidence_text": sentence,
                            }
                        )

    cleaned = dict(payload)
    cleaned["entities"] = list(entities_by_id.values())
    cleaned["events"] = list(event_by_id.values())
    cleaned["dynamic_edge_types"] = list(payload.get("dynamic_edge_types", []) or [])
    cleaned["relations"] = _dedupe_relations(_suppress_redundant_related(relations))
    return cleaned
