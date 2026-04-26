from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from ..config import GraphStackSettings
from .types import GraphDocument, GraphEntity, GraphRelation, GraphSnapshot


@dataclass
class Neo4jQdrantGraphStore:
    settings: GraphStackSettings
    _graphs: dict[str, GraphSnapshot] = field(default_factory=dict)

    def replace_graph(self, graph_id: str, documents: Iterable[GraphDocument]) -> None:
        nodes_by_id: dict[str, GraphEntity] = {}
        edges_by_id: dict[str, GraphRelation] = {}
        document_count = 0

        for document in documents:
            document_count += 1
            for entity in document.entities:
                nodes_by_id[entity.node_id] = entity
            for relation in document.relations:
                edges_by_id[relation.edge_id] = relation

        self._graphs[graph_id] = GraphSnapshot(
            graph_id=graph_id,
            nodes=list(nodes_by_id.values()),
            edges=list(edges_by_id.values()),
            metadata={"document_count": document_count},
        )

    def get_graph_snapshot(self, graph_id: str) -> GraphSnapshot:
        snapshot = self._graphs.get(graph_id)
        if snapshot is None:
            return GraphSnapshot(graph_id=graph_id)
        return snapshot

