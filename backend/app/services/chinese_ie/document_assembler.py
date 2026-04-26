from __future__ import annotations

import hashlib

from ...graph_store.types import GraphDocument, GraphEntity, GraphRelation
from .event_extractors import ensure_event_candidates


class ChineseGraphDocumentAssembler:
    def build(self, graph_id: str, chunk_id: str, text: str, payload: dict) -> GraphDocument:
        entity_nodes = [
            GraphEntity(
                node_id=entity["id"],
                name=entity["name"],
                entity_type=entity.get("entity_type", "entity"),
                aliases=list(entity.get("aliases", [])),
                summary=entity.get("summary", ""),
                attributes=dict(entity.get("attributes", {}) or {}),
            )
            for entity in payload.get("entities", [])
        ]
        event_nodes = [
            GraphEntity(
                node_id=event["id"],
                name=event["name"],
                entity_type=event.get("entity_type", "event"),
                aliases=list(event.get("aliases", [])),
                summary=event.get("summary", ""),
                attributes=dict(event.get("attributes", {}) or {}),
            )
            for event in ensure_event_candidates(payload, text)
        ]
        relations = [
            GraphRelation(
                edge_id=relation.get("edge_id") or self._stable_id(
                    "edge",
                    f"{relation['source']}:{relation['target']}:{relation['relation_type']}:{relation.get('fact', '')}",
                ),
                source_node_id=relation["source"],
                target_node_id=relation["target"],
                relation_type=relation["relation_type"],
                fact=relation.get("fact", ""),
                evidence_text=relation.get("evidence_text", relation.get("fact", "")),
            )
            for relation in payload.get("relations", [])
        ]
        return GraphDocument(
            graph_id=graph_id,
            chunk_id=chunk_id,
            text=text,
            entities=entity_nodes + event_nodes,
            relations=relations,
        )

    def _stable_id(self, prefix: str, raw_value: str) -> str:
        digest = hashlib.sha1(raw_value.encode("utf-8")).hexdigest()[:12]
        return f"{prefix}_{digest}"
