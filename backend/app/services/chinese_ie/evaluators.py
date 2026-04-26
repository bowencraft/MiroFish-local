from __future__ import annotations

from collections import Counter


class GraphQualityEvaluator:
    def evaluate(self, nodes: list[dict], edges: list[dict], expected: dict) -> dict:
        normalized_names = [self._normalize_name(node.get("name", "")) for node in nodes if node.get("name")]
        name_counts = Counter(normalized_names)
        duplicate_clusters = sum(1 for count in name_counts.values() if count > 1)
        edge_count = len(edges)
        event_node_count = sum(1 for node in nodes if node.get("entity_type") == "event")
        person_node_count = sum(1 for node in nodes if node.get("entity_type") == "person")
        noisy_node_count = sum(1 for node in nodes if self._is_noisy_name(node.get("name", "")))
        relation_types = Counter(edge.get("relation_type", "") for edge in edges if edge.get("relation_type"))
        relation_density = edge_count / max(person_node_count, 1)
        meaningful_relation_count = sum(
            1 for edge in edges if edge.get("relation_type") and edge.get("relation_type") != "RELATED_TO"
        )

        passes = duplicate_clusters <= expected.get("max_duplicate_name_clusters", 0)
        passes = passes and edge_count >= expected.get("min_edge_count", 0)
        if expected.get("require_event_nodes"):
            passes = passes and event_node_count > 0
        passes = passes and len(relation_types) >= expected.get("min_distinct_relation_types", 1)
        passes = passes and person_node_count >= expected.get("min_person_node_count", 0)
        passes = passes and relation_density >= expected.get("min_relation_density", 0)

        return {
            "passes": passes,
            "duplicate_name_clusters": duplicate_clusters,
            "edge_count": edge_count,
            "event_node_count": event_node_count,
            "person_node_count": person_node_count,
            "canonicalized_person_count": len({name for name in normalized_names if name}),
            "noisy_node_count": noisy_node_count,
            "distinct_relation_types": len(relation_types),
            "meaningful_relation_count": meaningful_relation_count,
            "relation_density": relation_density,
        }

    def _normalize_name(self, value: str) -> str:
        normalized = value.strip().lower()
        for suffix in ("子爵", "伯爵", "侯爵", "公爵", "大人", "先生", "女士"):
            normalized = normalized.removesuffix(suffix)
        return normalized

    def _is_noisy_name(self, value: str) -> bool:
        stripped = value.strip()
        if not stripped:
            return True
        if len(stripped) > 24 or any(token in stripped for token in ("http", "[", "]", "章节", "报告")):
            return True
        return False
