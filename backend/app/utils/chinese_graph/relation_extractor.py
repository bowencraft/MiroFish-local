"""Schema-constrained local relation extraction for Chinese graph builds."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from graphiti_core.nodes import EntityNode

from .types import ChineseRelationCandidate


@dataclass(frozen=True)
class RelationRule:
    relation_name: str
    keywords: tuple[str, ...]
    source_categories: set[str]
    target_categories: set[str]


class SchemaConstrainedRelationExtractor:
    """Extract only relations that are supported by the active ontology."""

    BASE_RULES = (
        RelationRule("FOUNDED", ("创办", "创立", "成立"), {"person"}, {"organization"}),
        RelationRule("WORKS_FOR", ("加入", "入职", "任职", "担任", "就职", "供职"), {"person"}, {"organization"}),
        RelationRule("COLLABORATES_WITH", ("合作", "共同", "联合", "协作", "共创"), {"person", "organization"}, {"person", "organization"}),
        RelationRule("REPORTS_ON", ("报道", "采访", "记录", "叙述"), {"person", "organization"}, {"person", "organization"}),
        RelationRule("REGULATES", ("监管", "整治", "处罚", "判处"), {"person", "organization"}, {"person", "organization"}),
        RelationRule("SUPPORTS", ("支持", "拥护", "帮助", "救助", "劝说"), {"person", "organization"}, {"person", "organization"}),
        RelationRule("OPPOSES", ("反对", "抨击", "批评", "迫逐", "放逐", "焚毁", "杀害"), {"person", "organization"}, {"person", "organization"}),
        RelationRule("RESPONDS_TO", ("回应", "答复", "回击"), {"person", "organization"}, {"person", "organization"}),
        RelationRule("TREATS", ("治疗", "诊治", "医治", "缝合"), {"person"}, {"person"}),
        RelationRule("MARRIED_TO", ("结婚", "嫁给", "娶了", "求爱", "爱上"), {"person"}, {"person"}),
        RelationRule("STUDIES_AT", ("就读", "考入", "毕业于"), {"person"}, {"organization"}),
        RelationRule("TEACHES_AT", ("任教", "执教", "讲授"), {"person"}, {"organization"}),
        RelationRule("MEMBER_OF", ("加入了", "属于", "隶属", "成员", "首领", "信徒"), {"person"}, {"organization"}),
        RelationRule("AFFILIATED_WITH", ("隶属", "所属", "附属于"), {"person"}, {"organization"}),
        RelationRule("FOLLOWS", ("关注", "追随", "跟随"), {"person"}, {"person", "organization"}),
        RelationRule("COMMENTS_ON", ("评论", "评价", "解读", "分析"), {"person"}, {"person", "organization"}),
        RelationRule("WRITES_FOR", ("撰稿", "供稿", "写作", "发表在"), {"person"}, {"organization"}),
        RelationRule("PUBLISHES_WORK", ("出版", "发行"), {"organization"}, {"person"}),
    )

    def __init__(
        self,
        *,
        edge_types: dict[str, Any] | None = None,
        edge_type_map: dict[tuple[str, str], list[str]] | None = None,
    ) -> None:
        self.edge_types = edge_types or {}
        self.edge_type_map = edge_type_map or {}
        self.available_edge_labels = set(self.edge_types.keys())

    def extract(
        self,
        *,
        sentence: str,
        mentioned_nodes: list[EntityNode],
        entity_category_fn,
        primary_label_fn,
    ) -> list[ChineseRelationCandidate]:
        if len(mentioned_nodes) < 2:
            return []

        relations: list[ChineseRelationCandidate] = []
        seen: set[tuple[str, str, str]] = set()

        for rule in self._active_rules():
            keyword_position = self._first_keyword_position(sentence, rule.keywords)
            if keyword_position < 0:
                continue

            source = self._nearest_node(
                sentence,
                mentioned_nodes,
                before=keyword_position,
                categories=rule.source_categories,
                entity_category_fn=entity_category_fn,
            )
            target = self._nearest_node(
                sentence,
                mentioned_nodes,
                after=keyword_position,
                categories=rule.target_categories,
                entity_category_fn=entity_category_fn,
            )

            if source is None or target is None or source.uuid == target.uuid:
                continue
            if not self._is_allowed_pair(rule.relation_name, primary_label_fn(source), primary_label_fn(target)):
                continue

            key = (source.name, target.name, rule.relation_name)
            if key in seen:
                continue
            seen.add(key)
            relations.append(
                ChineseRelationCandidate(
                    relation_name=rule.relation_name,
                    source_name=source.name,
                    target_name=target.name,
                    source_category=entity_category_fn(source),
                    target_category=entity_category_fn(target),
                    evidence=sentence,
                    confidence=0.9,
                )
            )

        if relations:
            return relations

        if len(mentioned_nodes) == 2 and re.search(r"(与|和|共同|一起|之间|对)", sentence):
            source, target = mentioned_nodes
            relation_name = "RELATED_TO"
            if self.available_edge_labels and relation_name not in self.available_edge_labels:
                return []
            if not self._is_allowed_pair(relation_name, primary_label_fn(source), primary_label_fn(target)):
                return []
            return [
                ChineseRelationCandidate(
                    relation_name=relation_name,
                    source_name=source.name,
                    target_name=target.name,
                    source_category=entity_category_fn(source),
                    target_category=entity_category_fn(target),
                    evidence=sentence,
                    confidence=0.4,
                )
            ]

        return []

    def _active_rules(self) -> list[RelationRule]:
        if not self.available_edge_labels:
            return list(self.BASE_RULES)
        return [rule for rule in self.BASE_RULES if rule.relation_name in self.available_edge_labels]

    def _is_allowed_pair(self, relation_name: str, source_label: str, target_label: str) -> bool:
        if not self.edge_type_map:
            return True
        allowed = self.edge_type_map.get((source_label, target_label))
        if allowed is not None:
            return relation_name in allowed
        entity_allowed = self.edge_type_map.get(("Entity", "Entity"))
        if entity_allowed is not None:
            return relation_name in entity_allowed
        return True

    def _nearest_node(
        self,
        sentence: str,
        nodes: list[EntityNode],
        *,
        before: int | None = None,
        after: int | None = None,
        categories: set[str],
        entity_category_fn,
    ) -> EntityNode | None:
        best: tuple[int, EntityNode] | None = None
        for node in nodes:
            category = entity_category_fn(node)
            if category not in categories:
                continue
            position = self._node_position(sentence, node)
            if position < 0:
                continue
            if before is not None and position >= before:
                continue
            if after is not None and position <= after:
                continue
            distance = abs((before if before is not None else after or 0) - position)
            if best is None or distance < best[0]:
                best = (distance, node)
        return best[1] if best else None

    def _node_position(self, sentence: str, node: EntityNode) -> int:
        aliases = [node.name] + list(node.attributes.get("aliases") or [])
        positions = [sentence.find(alias) for alias in aliases if alias and alias in sentence]
        return min(positions) if positions else -1

    def _first_keyword_position(self, sentence: str, keywords: tuple[str, ...]) -> int:
        positions = [sentence.find(keyword) for keyword in keywords if keyword in sentence]
        return min(positions) if positions else -1
