from __future__ import annotations

from typing import Any

from ..graph_store.factory import create_graph_store


class GraphQueryService:
    """Read/search adapter over the local graph store."""

    def __init__(self, graph_store=None, llm_client=None):
        self.graph_store = graph_store or create_graph_store()
        self.llm_client = llm_client

    def get_graph_snapshot(self, graph_id: str):
        return self.graph_store.get_graph_snapshot(graph_id)

    def list_nodes(self, graph_id: str) -> list[dict[str, Any]]:
        snapshot = self.get_graph_snapshot(graph_id)
        return [self._node_to_dict(node) for node in snapshot.nodes]

    def list_edges(self, graph_id: str, include_temporal: bool = True) -> list[dict[str, Any]]:
        del include_temporal
        snapshot = self.get_graph_snapshot(graph_id)
        node_names = {node.node_id: node.name for node in snapshot.nodes}
        return [self._edge_to_dict(edge, node_names=node_names) for edge in snapshot.edges]

    def get_node(self, graph_id: str, node_uuid: str) -> dict[str, Any] | None:
        for node in self.list_nodes(graph_id):
            if node["uuid"] == node_uuid:
                return node
        return None

    def get_node_edges(self, graph_id: str, node_uuid: str) -> list[dict[str, Any]]:
        return [
            edge
            for edge in self.list_edges(graph_id)
            if edge["source_node_uuid"] == node_uuid or edge["target_node_uuid"] == node_uuid
        ]

    def get_entities_by_type(self, graph_id: str, entity_type: str) -> list[dict[str, Any]]:
        normalized = entity_type.lower()
        return [
            node
            for node in self.list_nodes(graph_id)
            if any(label.lower() == normalized for label in node["labels"])
        ]

    def search_graph(
        self,
        graph_id: str,
        query: str,
        limit: int = 10,
        scope: str = "edges",
    ) -> dict[str, Any]:
        tokens = self._query_tokens(query)
        all_nodes = self.list_nodes(graph_id)
        all_edges = self.list_edges(graph_id)

        matched_edges: list[tuple[int, dict[str, Any]]] = []
        matched_nodes: list[tuple[int, dict[str, Any]]] = []

        if scope in {"edges", "both"}:
            for edge in all_edges:
                score = self._score_text(tokens, [edge["fact"], edge["name"]])
                if score > 0:
                    matched_edges.append((score, edge))

        if scope in {"nodes", "both"}:
            for node in all_nodes:
                score = self._score_text(tokens, [node["name"], node["summary"], " ".join(node["labels"])])
                if score > 0:
                    matched_nodes.append((score, node))

        matched_edges.sort(key=lambda item: item[0], reverse=True)
        matched_nodes.sort(key=lambda item: item[0], reverse=True)

        limited_edges = [edge for _, edge in matched_edges[:limit]]
        limited_nodes = [node for _, node in matched_nodes[:limit]]

        facts = [edge["fact"] for edge in limited_edges if edge["fact"]]
        for node in limited_nodes:
            if node["summary"]:
                facts.append(f"[{node['name']}]: {node['summary']}")

        return {
            "facts": facts,
            "edges": limited_edges,
            "nodes": limited_nodes,
            "query": query,
            "total_count": len(facts),
        }

    def get_entity_summary(self, graph_id: str, entity_name: str) -> dict[str, Any]:
        entity_node = None
        for node in self.list_nodes(graph_id):
            if node["name"].lower() == entity_name.lower():
                entity_node = node
                break

        related_edges = self.get_node_edges(graph_id, entity_node["uuid"]) if entity_node else []
        search_result = self.search_graph(graph_id=graph_id, query=entity_name, limit=20, scope="both")
        return {
            "entity_name": entity_name,
            "entity_info": entity_node,
            "related_facts": search_result["facts"],
            "related_edges": related_edges,
            "total_relations": len(related_edges),
        }

    def get_graph_statistics(self, graph_id: str) -> dict[str, Any]:
        nodes = self.list_nodes(graph_id)
        edges = self.list_edges(graph_id)

        entity_types: dict[str, int] = {}
        for node in nodes:
            for label in node["labels"]:
                if label not in {"Entity", "Node"}:
                    entity_types[label] = entity_types.get(label, 0) + 1

        relation_types: dict[str, int] = {}
        for edge in edges:
            relation_name = edge["name"]
            relation_types[relation_name] = relation_types.get(relation_name, 0) + 1

        return {
            "graph_id": graph_id,
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "entity_types": entity_types,
            "relation_types": relation_types,
        }

    def get_simulation_context(
        self,
        graph_id: str,
        simulation_requirement: str,
        limit: int = 30,
    ) -> dict[str, Any]:
        search_result = self.search_graph(graph_id=graph_id, query=simulation_requirement, limit=limit, scope="edges")
        nodes = self.list_nodes(graph_id)
        entities = []
        for node in nodes:
            custom_labels = [label for label in node["labels"] if label not in {"Entity", "Node"}]
            if custom_labels:
                entities.append(
                    {
                        "name": node["name"],
                        "type": custom_labels[0],
                        "summary": node["summary"],
                    }
                )

        return {
            "simulation_requirement": simulation_requirement,
            "related_facts": search_result["facts"],
            "graph_statistics": self.get_graph_statistics(graph_id),
            "entities": entities[:limit],
            "total_entities": len(entities),
        }

    def _node_to_dict(self, node) -> dict[str, Any]:
        labels = ["Entity"]
        if node.entity_type:
            labels.append(node.entity_type)
        return {
            "uuid": node.node_id,
            "name": node.name,
            "labels": labels,
            "summary": "",
            "attributes": {"aliases": list(node.aliases)},
        }

    def _edge_to_dict(self, edge, node_names: dict[str, str]) -> dict[str, Any]:
        return {
            "uuid": edge.edge_id,
            "name": edge.relation_type,
            "fact": edge.fact,
            "source_node_uuid": edge.source_node_id,
            "target_node_uuid": edge.target_node_id,
            "source_node_name": node_names.get(edge.source_node_id),
            "target_node_name": node_names.get(edge.target_node_id),
            "created_at": None,
            "valid_at": None,
            "invalid_at": None,
            "expired_at": None,
        }

    def _query_tokens(self, query: str) -> list[str]:
        normalized = query.lower().replace(",", " ").replace("，", " ")
        tokens = [part.strip() for part in normalized.split() if part.strip()]
        return tokens or [normalized.strip()]

    def _score_text(self, tokens: list[str], values: list[str]) -> int:
        haystack = " ".join(value for value in values if value).lower()
        if not haystack:
            return 0

        score = 0
        for token in tokens:
            if token and token in haystack:
                score += max(10, len(token))
        joined = " ".join(tokens).strip()
        if joined and joined in haystack:
            score += 100
        return score
