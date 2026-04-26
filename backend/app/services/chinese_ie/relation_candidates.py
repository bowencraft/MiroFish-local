from __future__ import annotations

import re
from typing import Any


_DEFAULT_KEYWORDS = {
    "INHERITS": ("继承",),
    "LOVES": ("爱上", "求爱"),
    "COURTS": ("求爱", "追求"),
    "MARRIES": ("婚礼", "结婚", "迎娶"),
    "EXILES": ("驱逐", "流放"),
    "RETURNS_TO": ("返回", "回到"),
    "TREATS": ("救治", "救活", "缝合"),
    "KIN_OF": ("父亲", "母亲", "儿子", "侄子"),
    "WITNESSES": ("见证", "目睹"),
    "OPPOSES": ("对抗", "反对"),
    "PARTICIPATES_IN": ("参加", "展开", "举行", "发生", "前往", "返回", "决斗", "战争", "婚礼", "缝合", "救活"),
    "RELATED_TO": ("陪同", "帮助", "协助"),
}


def extract_relation_candidates(text: str, ontology: dict[str, Any], payload: dict, profile=None) -> list[dict]:
    entities = payload.get("entities", []) or []
    events = payload.get("events", []) or []
    if not entities and not events:
        return []

    candidates: list[dict] = []
    edge_types = [edge_type.get("name", "") for edge_type in ontology.get("edge_types", []) if edge_type.get("name")]
    keyword_map = dict(_DEFAULT_KEYWORDS)
    if profile is not None:
        for relation_type, keywords in profile.relation_keywords.items():
            keyword_map[relation_type] = keywords
            if relation_type not in edge_types:
                edge_types.append(relation_type)

    for sentence in _split_sentences(text):
        sentence_entities = _mentioned_entities(sentence, entities)
        sentence_events = _mentioned_events(sentence, events)
        if not sentence_entities and not sentence_events:
            continue

        for relation_type in edge_types:
            keywords = keyword_map.get(relation_type, (relation_type,))
            keyword = next((token for token in keywords if token in sentence), None)
            if not keyword:
                continue
            if relation_type == "PARTICIPATES_IN":
                candidates.extend(_event_relations(sentence, sentence_entities, sentence_events, relation_type))
                continue
            if relation_type == "WITNESSES":
                candidates.extend(_event_relations(sentence, sentence_entities, sentence_events, relation_type))
                continue
            pair = _entity_pair_for_keyword(sentence, sentence_entities, keyword)
            if pair is None:
                continue
            source, target = pair
            candidates.append(
                {
                    "source": source["id"],
                    "target": target["id"],
                    "source_name": source["name"],
                    "target_name": target["name"],
                    "relation_type": relation_type,
                    "evidence_text": sentence,
                }
            )

    return _dedupe_relation_candidates(candidates)


def _split_sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"[。！？\n]+", text) if part.strip()]


def _mentioned_entities(sentence: str, entities: list[dict]) -> list[dict]:
    ranked = []
    for entity in entities:
        mentions = [entity["name"], *list(entity.get("aliases", []) or [])]
        match_positions = [sentence.find(str(name)) for name in mentions if str(name) and sentence.find(str(name)) >= 0]
        if not match_positions:
            continue
        ranked.append((min(match_positions), entity))
    return [entity for _, entity in sorted(ranked, key=lambda item: item[0])]


def _mentioned_events(sentence: str, events: list[dict]) -> list[dict]:
    return [event for event in events if event["name"] in sentence or any(alias in sentence for alias in event.get("aliases", []) or [])]


def _entity_pair_for_keyword(sentence: str, entities: list[dict], keyword: str) -> tuple[dict, dict] | None:
    if len(entities) < 2:
        return None
    keyword_index = sentence.find(keyword)
    before = [entity for entity in entities if sentence.find(entity["name"]) < keyword_index]
    after = [entity for entity in entities if sentence.find(entity["name"]) > keyword_index]
    if before and after:
        return before[-1], after[0]
    if len(entities) >= 2:
        return entities[0], entities[1]
    return None


def _event_relations(sentence: str, entities: list[dict], events: list[dict], relation_type: str) -> list[dict]:
    relations = []
    if not entities or not events:
        return relations
    for entity in entities[:3]:
        for event in events[:2]:
            relations.append(
                {
                    "source": entity["id"],
                    "target": event["id"],
                    "source_name": entity["name"],
                    "target_name": event["name"],
                    "relation_type": relation_type,
                    "evidence_text": sentence,
                }
            )
    return relations


def _dedupe_relation_candidates(candidates: list[dict]) -> list[dict]:
    deduped: dict[tuple[str, str, str], dict] = {}
    for candidate in candidates:
        key = (candidate["source"], candidate["target"], candidate["relation_type"])
        current = deduped.get(key)
        if current is None or len(candidate.get("evidence_text", "")) < len(current.get("evidence_text", "")):
            deduped[key] = candidate
    return list(deduped.values())
