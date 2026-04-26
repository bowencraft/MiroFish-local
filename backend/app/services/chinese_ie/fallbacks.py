from __future__ import annotations

import hashlib
import re
from typing import Any

from ...graph_store.types import GraphEntity, GraphRelation
from .document_assembler import ChineseGraphDocumentAssembler
from .evidence import normalize_evidence_text
from ..text_processor import TextProcessor


class HeuristicChineseGraphFallback:
    """Temporary candidate extractor based on the previous regex/keyword flow."""

    _SPAN_PATTERN = re.compile(r"[A-Za-z\u4e00-\u9fff·]{2,24}")
    _PUNCTUATION_PATTERN = re.compile(r"[，。；：、“”\"'（）()【】\[\]\s]+")
    _RELATION_KEYWORDS = {
        "INHERITS": ("继承",),
        "FOUNDED": ("创办", "创立", "成立"),
        "WORKS_FOR": ("加入", "任职", "担任", "供职"),
        "RELATED_TO": ("与", "和", "关联"),
    }

    def extract(self, text: str, ontology: dict[str, Any]):
        entity_names = [item.get("name", "") for item in ontology.get("entity_types", []) if item.get("name")]
        candidates: dict[str, dict[str, Any]] = {}
        relations: list[dict[str, Any]] = []

        for edge_spec in self._parse_edge_specs(ontology):
            extracted = self._extract_relation(text=text, edge_spec=edge_spec)
            if extracted is None:
                continue

            source_name, target_name, evidence = extracted
            source_type = edge_spec["source_type"] or self._default_entity_type(entity_names)
            target_type = edge_spec["target_type"] or self._default_entity_type(entity_names, fallback="entity")
            source_id = self._stable_id("node", f"{source_type}:{source_name}")
            target_id = self._stable_id("node", f"{target_type}:{target_name}")
            candidates[source_id] = {
                "id": source_id,
                "name": source_name,
                "entity_type": source_type,
                "aliases": [],
            }
            candidates[target_id] = {
                "id": target_id,
                "name": target_name,
                "entity_type": target_type,
                "aliases": [],
            }
            relations.append(
                {
                    "edge_id": self._stable_id("edge", f"{edge_spec['name']}:{source_id}:{target_id}:{evidence}"),
                    "source": source_id,
                    "target": target_id,
                    "relation_type": edge_spec["name"],
                    "fact": evidence,
                    "evidence_text": evidence,
                }
            )

        return {
            "entities": list(candidates.values()),
            "relations": relations,
            "events": [],
        }

    def build_graph_document(self, request):
        chunks = TextProcessor.split_text(
            request.text,
            chunk_size=request.chunk_size,
            overlap=request.chunk_overlap,
        )
        assembler = ChineseGraphDocumentAssembler()
        all_entities: dict[str, dict[str, Any]] = {}
        all_relations: dict[str, dict[str, Any]] = {}
        all_events: dict[str, dict[str, Any]] = {}
        documents = []

        for index, chunk in enumerate(chunks, start=1):
            extracted = self.extract(chunk, request.ontology)
            entities = extracted["entities"]
            relations = extracted["relations"]
            events = extracted.get("events", [])
            for entity in entities:
                all_entities[entity["id"]] = entity
            for relation in relations:
                all_relations[relation["edge_id"]] = relation
            for event in events:
                all_events[event["id"]] = event
            documents.append(
                assembler.build(
                    graph_id=request.graph_id,
                    chunk_id=f"{request.graph_id}_chunk_{index}",
                    text=chunk,
                    payload={
                        "entities": entities,
                        "relations": relations,
                        "events": events,
                    },
                )
            )

        return {
            "documents": documents,
            "nodes": [
                *[
                    GraphEntity(
                        node_id=entity["id"],
                        name=entity["name"],
                        entity_type=entity.get("entity_type", "entity"),
                        aliases=list(entity.get("aliases", [])),
                    )
                    for entity in all_entities.values()
                ],
                *[
                    GraphEntity(
                        node_id=event["id"],
                        name=event["name"],
                        entity_type=event.get("entity_type", "event"),
                        aliases=list(event.get("aliases", [])),
                    )
                    for event in all_events.values()
                ],
            ],
            "edges": [
                GraphRelation(
                    edge_id=relation["edge_id"],
                    source_node_id=relation["source"],
                    target_node_id=relation["target"],
                    relation_type=relation["relation_type"],
                    fact=relation.get("fact", ""),
                    evidence_text=relation.get("evidence_text", relation.get("fact", "")),
                )
                for relation in all_relations.values()
            ],
        }

    def _parse_edge_specs(self, ontology: dict[str, Any]) -> list[dict[str, str | None]]:
        specs: list[dict[str, str | None]] = []
        for edge_type in ontology.get("edge_types", []):
            source_targets = edge_type.get("source_targets") or []
            if source_targets:
                for source_target in source_targets:
                    specs.append(
                        {
                            "name": edge_type["name"],
                            "source_type": source_target.get("source"),
                            "target_type": source_target.get("target"),
                        }
                    )
                continue
            specs.append(
                {
                    "name": edge_type["name"],
                    "source_type": edge_type.get("source_entity_type"),
                    "target_type": edge_type.get("target_entity_type"),
                }
            )
        return specs

    def _extract_relation(self, *, text: str, edge_spec: dict[str, str | None]) -> tuple[str, str, str] | None:
        keywords = self._RELATION_KEYWORDS.get(edge_spec["name"].upper(), (edge_spec["name"],))
        for keyword in keywords:
            if keyword not in text:
                continue
            left, _, right = text.partition(keyword)
            source_name = self._extract_span_candidate(left, prefer_tail=True)
            target_name = self._extract_span_candidate(right, prefer_tail=False)
            if not source_name or not target_name:
                continue
            evidence = normalize_evidence_text(text)
            return source_name, target_name, evidence
        return None

    def _extract_span_candidate(self, text: str, *, prefer_tail: bool) -> str | None:
        cleaned = self._PUNCTUATION_PATTERN.sub(" ", text)
        cleaned = re.sub(r"\b(?:了|的|其|该|他|她|它)\b", " ", cleaned)
        matches = self._SPAN_PATTERN.findall(cleaned)
        if not matches:
            return None
        candidate = matches[-1] if prefer_tail else matches[0]
        return candidate.strip()

    def _default_entity_type(self, entity_names: list[str], fallback: str = "entity") -> str:
        return entity_names[0] if entity_names else fallback

    def _stable_id(self, prefix: str, raw_value: str) -> str:
        digest = hashlib.sha1(raw_value.encode("utf-8")).hexdigest()[:12]
        return f"{prefix}_{digest}"
