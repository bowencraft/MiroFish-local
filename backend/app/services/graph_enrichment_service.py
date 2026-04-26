from __future__ import annotations

import hashlib
from collections import defaultdict

from ..graph_store.types import GraphDocument, GraphEntity, GraphRelation


class GraphEnrichmentService:
    """Add deterministic connectivity and relationship-aware summaries to local graphs."""

    _PERSON_TYPES = {"person", "agent"}
    _EVENT_TYPES = {"event"}

    def enrich_documents(self, graph_id: str, documents: list[GraphDocument]) -> list[GraphDocument]:
        if not documents:
            return documents

        nodes_by_id = self._collect_nodes(documents)
        edges_by_id = self._collect_edges(documents)
        if not nodes_by_id:
            return documents

        degrees = self._degree(nodes_by_id, edges_by_id.values())
        for node_id, degree in list(degrees.items()):
            if degree > 0:
                continue
            target = self._target_for_isolated_node(nodes_by_id[node_id], nodes_by_id, degrees)
            if target is None:
                continue
            edge = self._connectivity_edge(graph_id, nodes_by_id[node_id], target)
            if edge.edge_id not in edges_by_id:
                edges_by_id[edge.edge_id] = edge
                degrees[edge.source_node_id] += 1
                degrees[edge.target_node_id] += 1

        adjacency = self._adjacency(edges_by_id.values())
        enriched_nodes = {
            node_id: GraphEntity(
                node_id=node.node_id,
                name=node.name,
                entity_type=node.entity_type,
                aliases=list(node.aliases),
                summary=self._summary_for_node(node, nodes_by_id, adjacency),
                attributes=dict(node.attributes),
            )
            for node_id, node in nodes_by_id.items()
        }

        return [
            GraphDocument(
                graph_id=graph_id,
                chunk_id=f"{graph_id}_enriched",
                text="\n".join(document.text for document in documents if document.text),
                entities=list(enriched_nodes.values()),
                relations=list(edges_by_id.values()),
            )
        ]

    def _collect_nodes(self, documents: list[GraphDocument]) -> dict[str, GraphEntity]:
        nodes_by_id: dict[str, GraphEntity] = {}
        for document in documents:
            for node in document.entities:
                existing = nodes_by_id.get(node.node_id)
                if existing is None:
                    nodes_by_id[node.node_id] = node
                    continue
                aliases = list(dict.fromkeys([*existing.aliases, *node.aliases]))
                attributes = {**existing.attributes, **node.attributes}
                nodes_by_id[node.node_id] = GraphEntity(
                    node_id=node.node_id,
                    name=node.name or existing.name,
                    entity_type=node.entity_type or existing.entity_type,
                    aliases=aliases,
                    summary=node.summary or existing.summary,
                    attributes=attributes,
                )
        return nodes_by_id

    def _collect_edges(self, documents: list[GraphDocument]) -> dict[str, GraphRelation]:
        edges_by_id: dict[str, GraphRelation] = {}
        for document in documents:
            for edge in document.relations:
                edges_by_id[edge.edge_id] = edge
        return edges_by_id

    def _degree(self, nodes_by_id: dict[str, GraphEntity], edges) -> dict[str, int]:
        degrees = {node_id: 0 for node_id in nodes_by_id}
        for edge in edges:
            if edge.source_node_id in degrees:
                degrees[edge.source_node_id] += 1
            if edge.target_node_id in degrees:
                degrees[edge.target_node_id] += 1
        return degrees

    def _target_for_isolated_node(
        self,
        node: GraphEntity,
        nodes_by_id: dict[str, GraphEntity],
        degrees: dict[str, int],
    ) -> GraphEntity | None:
        candidates = [candidate for candidate in nodes_by_id.values() if candidate.node_id != node.node_id]
        if not candidates:
            return None

        node_type = node.entity_type.lower()
        if node_type in {"place", "time"}:
            event = self._best_node(candidates, degrees, preferred_types=self._EVENT_TYPES)
            if event is not None:
                return event
        if node_type == "event":
            person = self._best_node(candidates, degrees, preferred_types=self._PERSON_TYPES)
            if person is not None:
                return person

        person = self._best_node(candidates, degrees, preferred_types=self._PERSON_TYPES)
        if person is not None:
            return person
        event = self._best_node(candidates, degrees, preferred_types=self._EVENT_TYPES)
        if event is not None:
            return event
        return self._best_node(candidates, degrees, preferred_types=None)

    def _best_node(
        self,
        candidates: list[GraphEntity],
        degrees: dict[str, int],
        *,
        preferred_types: set[str] | None,
    ) -> GraphEntity | None:
        filtered = [
            candidate
            for candidate in candidates
            if preferred_types is None or candidate.entity_type.lower() in preferred_types
        ]
        if not filtered:
            return None
        return sorted(filtered, key=lambda node: (-degrees.get(node.node_id, 0), node.name, node.node_id))[0]

    def _connectivity_edge(self, graph_id: str, source: GraphEntity, target: GraphEntity) -> GraphRelation:
        relation_type = self._connectivity_relation_type(source)
        fact = f"自动连接孤立节点：{source.name} 与 {target.name} 在文档中相关。"
        edge_id = self._stable_id("enrich_edge", f"{graph_id}:{source.node_id}:{target.node_id}:{relation_type}")
        return GraphRelation(
            edge_id=edge_id,
            source_node_id=source.node_id,
            target_node_id=target.node_id,
            relation_type=relation_type,
            fact=fact,
            evidence_text=fact,
        )

    def _connectivity_relation_type(self, node: GraphEntity) -> str:
        node_type = node.entity_type.lower()
        if node_type == "concept":
            return "SYMBOLIZES"
        if node_type == "place":
            return "LOCATED_IN"
        if node_type == "time":
            return "OCCURS_AT"
        if node_type == "event":
            return "PARTICIPATES_IN"
        return "ASSOCIATED_WITH"

    def _adjacency(self, edges) -> dict[str, list[GraphRelation]]:
        adjacency: dict[str, list[GraphRelation]] = defaultdict(list)
        for edge in edges:
            adjacency[edge.source_node_id].append(edge)
            adjacency[edge.target_node_id].append(edge)
        return adjacency

    def _summary_for_node(
        self,
        node: GraphEntity,
        nodes_by_id: dict[str, GraphEntity],
        adjacency: dict[str, list[GraphRelation]],
    ) -> str:
        adjacent_edges = adjacency.get(node.node_id, [])
        aliases = f"；别名：{', '.join(node.aliases[:4])}" if node.aliases else ""
        if not adjacent_edges:
            return node.summary or f"{node.name} 是一个 {node.entity_type} 节点{aliases}。"

        relation_phrases = []
        evidence_phrases = []
        for edge in adjacent_edges[:6]:
            other_id = edge.target_node_id if edge.source_node_id == node.node_id else edge.source_node_id
            other = nodes_by_id.get(other_id)
            other_name = other.name if other is not None else other_id
            relation_phrases.append(f"{edge.relation_type} -> {other_name}")
            evidence = edge.evidence_text or edge.fact
            if evidence:
                evidence_phrases.append(evidence.strip())

        relation_text = "；".join(dict.fromkeys(relation_phrases))
        evidence_text = "；证据：" + "；".join(dict.fromkeys(evidence_phrases[:2])) if evidence_phrases else ""
        return f"{node.name} 是 {node.entity_type} 节点{aliases}；已知关系：{relation_text}{evidence_text}。"

    def _stable_id(self, prefix: str, raw_value: str) -> str:
        digest = hashlib.sha1(raw_value.encode("utf-8")).hexdigest()[:12]
        return f"{prefix}_{digest}"
