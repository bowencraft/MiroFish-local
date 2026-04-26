from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class GraphEntity:
    node_id: str
    name: str
    entity_type: str
    aliases: list[str] = field(default_factory=list)
    summary: str = ""
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GraphRelation:
    edge_id: str
    source_node_id: str
    target_node_id: str
    relation_type: str
    fact: str
    evidence_text: str


@dataclass(slots=True)
class GraphDocument:
    graph_id: str
    chunk_id: str
    text: str
    entities: list[GraphEntity] = field(default_factory=list)
    relations: list[GraphRelation] = field(default_factory=list)


@dataclass(slots=True)
class GraphSnapshot:
    graph_id: str
    nodes: list[GraphEntity] = field(default_factory=list)
    edges: list[GraphRelation] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    def to_dict(self) -> dict[str, Any]:
        return {
            "graph_id": self.graph_id,
            "nodes": [
                {
                    "uuid": node.node_id,
                    "node_id": node.node_id,
                    "name": node.name,
                    "entity_type": node.entity_type,
                    "labels": ["Entity", node.entity_type],
                    "aliases": list(node.aliases),
                    "summary": node.summary,
                    "attributes": dict(node.attributes),
                }
                for node in self.nodes
            ],
            "edges": [
                {
                    "uuid": edge.edge_id,
                    "edge_id": edge.edge_id,
                    "source_node_uuid": edge.source_node_id,
                    "source_node_id": edge.source_node_id,
                    "target_node_uuid": edge.target_node_id,
                    "target_node_id": edge.target_node_id,
                    "fact_type": edge.relation_type,
                    "name": edge.relation_type,
                    "relation_type": edge.relation_type,
                    "fact": edge.fact,
                    "evidence_text": edge.evidence_text,
                }
                for edge in self.edges
            ],
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "metadata": dict(self.metadata),
        }
