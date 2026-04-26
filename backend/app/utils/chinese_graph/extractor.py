"""High-confidence Chinese graph extraction used by local Graphiti fast-path."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from graphiti_core.edges import EntityEdge
from graphiti_core.nodes import EntityNode

from .normalizer import ChineseEntityNormalizer
from .ontology_mapper import ChineseOntologyMapper
from .relation_extractor import SchemaConstrainedRelationExtractor
from .sentence_splitter import ChineseSentenceSplitter
from .types import ChineseEntityCandidate, ChineseRelationCandidate


class ChineseGraphExtractor:
    """Extract cleaner Chinese entities and relations for local graph builds."""

    ORG_PATTERN = re.compile(
        r"[\u4e00-\u9fffA-Za-z·]{2,24}(?:公司|集团|大学|学院|医院|委员会|政府|平台|媒体|银行|科技|资本|出版社|报社|电视台|研究院|研究所|中心|协会|社区|军队|教会|学校|机构|团队|公会|村|城)"
    )
    TITLED_PERSON_PATTERN = re.compile(
        r"[\u4e00-\u9fff·]{2,12}(?:子爵|伯爵|侯爵|医生|教授|记者|皇帝|首领|奶妈|学者|专家|官员|领主|将军|作家|导演|牧师|院长|会长|老师)"
    )
    FOREIGN_PERSON_PATTERN = re.compile(r"[\u4e00-\u9fff]{2,8}·[\u4e00-\u9fff]{2,8}")
    ROLE_PREFIX_PATTERN = re.compile(
        r"(?<![\u4e00-\u9fff])(?:侄子|奶妈|木匠|军医|牧羊女|父亲|母亲|修女|中尉|隐士)([\u4e00-\u9fff·]{2,10})(?=[、，,。；;）)\s]|$)"
    )
    PERSON_LIST_PATTERN = re.compile(r"(?:涉及人物|人物档案|核心人物(?:档案)?)[ ：:]?(.*)")
    LIST_SPLIT_PATTERN = re.compile(r"[、，,；;/]|(?:和|与|及)")

    def __init__(
        self,
        *,
        entity_types: dict[str, Any] | None = None,
        edge_types: dict[str, Any] | None = None,
        edge_type_map: dict[tuple[str, str], list[str]] | None = None,
        splitter: ChineseSentenceSplitter | None = None,
        normalizer: ChineseEntityNormalizer | None = None,
    ):
        self.splitter = splitter or ChineseSentenceSplitter()
        self.normalizer = normalizer or ChineseEntityNormalizer()
        self.mapper = ChineseOntologyMapper(entity_types, edge_types, edge_type_map)
        self.relation_extractor = SchemaConstrainedRelationExtractor(
            edge_types=edge_types,
            edge_type_map=edge_type_map,
        )
        self.seed_entities = self._build_seed_entities(entity_types or {})
        surname_tokens = sorted(self.normalizer.COMMON_SURNAMES, key=len, reverse=True)
        surname_pattern = "|".join(re.escape(token) for token in surname_tokens)
        self.surname_person_pattern = re.compile(
            rf"(?<![\u4e00-\u9fff])((?:{surname_pattern})[\u4e00-\u9fff]{{1,2}})(?=在|于|和|与|加入|创办|担任|表示|认为|说|称|指出|负责|救下|求爱|爱上|被|向)"
        )

    def extract_nodes(
        self,
        *,
        text: str,
        group_id: str,
        created_at: datetime,
    ) -> list[EntityNode]:
        candidate_map: dict[str, ChineseEntityCandidate] = {}

        for candidate in self._extract_seed_entities_from_text(text):
            candidate_map[candidate.canonical_name] = candidate

        for sentence in self.splitter.split(text):
            for candidate in self._extract_sentence_entities(sentence):
                existing = candidate_map.get(candidate.canonical_name)
                if existing is None:
                    candidate_map[candidate.canonical_name] = candidate
                    continue

                if existing.category == "person" and candidate.category != "person":
                    continue
                if candidate.category == "person" and existing.category != "person":
                    candidate_map[candidate.canonical_name] = candidate
                    continue
                if len(candidate.role_hints) > len(existing.role_hints):
                    candidate_map[candidate.canonical_name] = candidate

        nodes: list[EntityNode] = []
        for candidate in candidate_map.values():
            label = self.mapper.map_entity_label(candidate)
            if label is None:
                continue

            node = EntityNode(
                name=candidate.canonical_name,
                group_id=group_id,
                labels=[label],
                created_at=created_at,
                summary="",
                attributes={
                    "entity_category": candidate.category,
                    "source_sentence": candidate.sentence,
                    "aliases": list(candidate.aliases),
                    "role_hints": list(candidate.role_hints),
                },
            )
            nodes.append(node)

        return nodes

    def extract_edges(
        self,
        *,
        text: str,
        group_id: str,
        created_at: datetime,
        episode_uuid: str,
        valid_at: datetime,
        nodes: list[EntityNode],
    ) -> list[EntityEdge]:
        if len(nodes) < 2:
            return []

        nodes_by_name = {node.name: node for node in nodes}
        edges: list[EntityEdge] = []
        seen: set[tuple[str, str, str]] = set()

        for sentence in self.splitter.split(text):
            mentioned_nodes = self._mentioned_nodes(sentence, nodes)
            if len(mentioned_nodes) < 2:
                continue

            for relation in self._extract_sentence_relations(sentence, mentioned_nodes):
                source_node = nodes_by_name.get(relation.source_name)
                target_node = nodes_by_name.get(relation.target_name)
                if source_node is None or target_node is None or source_node.uuid == target_node.uuid:
                    continue

                source_label = self._primary_label(source_node)
                target_label = self._primary_label(target_node)
                relation_name = self.mapper.map_relation_name(relation, source_label, target_label)
                if relation_name is None:
                    continue

                edge_key = (source_node.uuid, target_node.uuid, relation_name)
                if edge_key in seen:
                    continue
                seen.add(edge_key)

                edges.append(
                    EntityEdge(
                        source_node_uuid=source_node.uuid,
                        target_node_uuid=target_node.uuid,
                        group_id=group_id,
                        created_at=created_at,
                        name=relation_name,
                        fact=relation.evidence,
                        episodes=[episode_uuid],
                        valid_at=valid_at,
                        invalid_at=None,
                        expired_at=None,
                        attributes={
                            "confidence": relation.confidence,
                            "source_uuid": source_node.uuid,
                            "target_uuid": target_node.uuid,
                        },
                    )
                )

        return edges

    def _build_seed_entities(
        self,
        entity_types: dict[str, Any],
    ) -> dict[str, ChineseEntityCandidate]:
        seeds: dict[str, ChineseEntityCandidate] = {}
        for label in entity_types:
            entity_category = self._category_from_label(label)
            model = entity_types[label]
            examples = getattr(model, "examples", []) or []
            for example in examples:
                normalized = self.normalizer.normalize(example)
                if not normalized:
                    continue
                if not self._allow_seed_candidate(normalized, entity_category):
                    continue
                candidate = ChineseEntityCandidate(
                    raw_name=example,
                    canonical_name=normalized,
                    category=entity_category,
                    sentence="ontology_example",
                    aliases=self._aliases_for_seed(normalized),
                    role_hints=self._role_hints(normalized, example, label),
                )
                seeds[normalized] = candidate
                for alias in candidate.aliases:
                    seeds.setdefault(
                        alias,
                        ChineseEntityCandidate(
                            raw_name=alias,
                            canonical_name=alias,
                            category=entity_category,
                            sentence="ontology_example_alias",
                            aliases=(normalized,),
                            role_hints=candidate.role_hints,
                        ),
                    )
        return seeds

    def _extract_seed_entities_from_text(self, text: str) -> list[ChineseEntityCandidate]:
        candidates: list[ChineseEntityCandidate] = []
        for seed_name, candidate in self.seed_entities.items():
            if seed_name and seed_name in text:
                candidates.append(candidate)
        return candidates

    def _extract_sentence_entities(self, sentence: str) -> list[ChineseEntityCandidate]:
        candidates: dict[tuple[str, str], ChineseEntityCandidate] = {}

        for candidate in self._extract_seed_entities_from_text(sentence):
            candidates[(candidate.canonical_name, candidate.category)] = candidate

        for candidate in self._extract_people_from_marked_list(sentence):
            candidates[(candidate.canonical_name, candidate.category)] = candidate

        for candidate in self._extract_titled_people(sentence):
            candidates[(candidate.canonical_name, candidate.category)] = candidate

        for candidate in self._extract_role_prefixed_people(sentence):
            candidates[(candidate.canonical_name, candidate.category)] = candidate

        for candidate in self._extract_surname_people(sentence):
            candidates[(candidate.canonical_name, candidate.category)] = candidate

        for candidate in self._extract_organizations(sentence):
            candidates[(candidate.canonical_name, candidate.category)] = candidate

        for candidate in self._extract_locations(sentence):
            candidates[(candidate.canonical_name, candidate.category)] = candidate

        return list(candidates.values())

    def _extract_people_from_marked_list(self, sentence: str) -> list[ChineseEntityCandidate]:
        match = self.PERSON_LIST_PATTERN.search(sentence)
        if not match:
            return []

        tail = re.split(r"(?:核心事件|动作分析|分析|原文引述)", match.group(1))[0]
        raw_items = [item.strip() for item in self.LIST_SPLIT_PATTERN.split(tail) if item.strip()]
        candidates: list[ChineseEntityCandidate] = []
        for item in raw_items:
            normalized = self.normalizer.normalize(item)
            if not normalized:
                continue
            category = self.normalizer.infer_category(normalized)
            if category == "unknown":
                category = "person"
            if category == "person":
                if not self._looks_like_explicit_person(normalized):
                    continue
            elif not self.normalizer.is_valid(normalized, category):
                continue
            candidates.append(
                ChineseEntityCandidate(
                    raw_name=item,
                    canonical_name=normalized,
                    category=category,
                    sentence=sentence,
                    role_hints=self._role_hints(normalized, sentence),
                )
            )
        return candidates

    def _extract_titled_people(self, sentence: str) -> list[ChineseEntityCandidate]:
        candidates: list[ChineseEntityCandidate] = []
        for pattern in (self.TITLED_PERSON_PATTERN, self.FOREIGN_PERSON_PATTERN):
            for match in pattern.finditer(sentence):
                normalized = self.normalizer.normalize(match.group(0))
                category = self.normalizer.infer_category(normalized)
                if category == "unknown":
                    category = "person"
                if category != "person" or not self.normalizer.is_valid(normalized, category):
                    continue
                candidates.append(
                    ChineseEntityCandidate(
                        raw_name=match.group(0),
                        canonical_name=normalized,
                        category="person",
                        sentence=sentence,
                        role_hints=self._role_hints(normalized, sentence),
                    )
                )
        return candidates

    def _extract_role_prefixed_people(self, sentence: str) -> list[ChineseEntityCandidate]:
        candidates: list[ChineseEntityCandidate] = []
        for match in self.ROLE_PREFIX_PATTERN.finditer(sentence):
            role = match.group(0)[: -len(match.group(1))]
            name = match.group(1)
            normalized = self.normalizer.normalize(name)
            if not normalized or not self._looks_like_explicit_person(normalized):
                continue
            hints = self._role_hints(normalized, sentence, role)
            candidates.append(
                ChineseEntityCandidate(
                    raw_name=match.group(0),
                    canonical_name=normalized,
                    category="person",
                    sentence=sentence,
                    aliases=(self.normalizer.normalize(match.group(0)),),
                    role_hints=hints,
                )
            )
        return candidates

    def _extract_surname_people(self, sentence: str) -> list[ChineseEntityCandidate]:
        candidates: list[ChineseEntityCandidate] = []
        for match in self.surname_person_pattern.finditer(sentence):
            normalized = self.normalizer.normalize(match.group(1))
            if not self.normalizer.is_valid(normalized, "person"):
                continue
            candidates.append(
                ChineseEntityCandidate(
                    raw_name=match.group(1),
                    canonical_name=normalized,
                    category="person",
                    sentence=sentence,
                    role_hints=self._role_hints(normalized, sentence),
                )
            )
        return candidates

    def _extract_organizations(self, sentence: str) -> list[ChineseEntityCandidate]:
        candidates: list[ChineseEntityCandidate] = []
        for match in self.ORG_PATTERN.finditer(sentence):
            normalized = self.normalizer.normalize(match.group(0))
            category = self.normalizer.infer_category(normalized)
            if category == "unknown":
                category = "organization"
            if category != "organization" or not self.normalizer.is_valid(normalized, category):
                continue
            candidates.append(
                ChineseEntityCandidate(
                    raw_name=match.group(0),
                    canonical_name=normalized,
                    category="organization",
                    sentence=sentence,
                    role_hints=self._role_hints(normalized, sentence),
                )
            )
        return candidates

    def _extract_locations(self, sentence: str) -> list[ChineseEntityCandidate]:
        candidates: list[ChineseEntityCandidate] = []
        for location in sorted(self.normalizer.MAJOR_LOCATIONS, key=len, reverse=True):
            if location not in sentence:
                continue
            candidates.append(
                ChineseEntityCandidate(
                    raw_name=location,
                    canonical_name=location,
                    category="location",
                    sentence=sentence,
                )
            )
        return candidates

    def _mentioned_nodes(self, sentence: str, nodes: list[EntityNode]) -> list[EntityNode]:
        matches: list[EntityNode] = []
        seen: set[str] = set()
        for node in sorted(nodes, key=lambda item: len(item.name), reverse=True):
            aliases = [node.name] + list(node.attributes.get("aliases") or [])
            if any(alias and alias in sentence for alias in aliases):
                if node.uuid not in seen:
                    matches.append(node)
                    seen.add(node.uuid)
        return matches

    def _extract_sentence_relations(
        self,
        sentence: str,
        mentioned_nodes: list[EntityNode],
    ) -> list[ChineseRelationCandidate]:
        return self.relation_extractor.extract(
            sentence=sentence,
            mentioned_nodes=mentioned_nodes,
            entity_category_fn=self._entity_category,
            primary_label_fn=self._primary_label,
        )

    def _entity_category(self, node: EntityNode) -> str:
        category = node.attributes.get("entity_category")
        if isinstance(category, str) and category:
            return category
        label = self._primary_label(node)
        if "Organization" in label or "Company" in label or "Media" in label or "University" in label:
            return "organization"
        if "Location" in label or "Place" in label or "City" in label:
            return "location"
        return "person"

    def _primary_label(self, node: EntityNode) -> str:
        labels = [label for label in node.labels if label != "Entity"]
        return labels[0] if labels else "Entity"

    def _category_from_label(self, entity_label: str) -> str:
        lowered = entity_label.lower()
        if any(token in lowered for token in ("company", "organization", "agency", "media", "university", "school", "hospital", "firm")):
            return "organization"
        if any(token in lowered for token in ("location", "place", "city", "region")):
            return "location"
        return "person"

    def _aliases_for_seed(self, normalized: str) -> tuple[str, ...]:
        aliases: set[str] = set()
        for title in self.normalizer.PERSON_TITLES:
            if normalized.endswith(title) and len(normalized) > len(title) + 1:
                alias = normalized[: -len(title)]
                if self._looks_like_explicit_person(alias):
                    aliases.add(alias)
        return tuple(sorted(aliases))

    def _role_hints(
        self,
        normalized: str,
        sentence: str,
        entity_label: str | None = None,
    ) -> tuple[str, ...]:
        hints: list[str] = []
        reference = f"{sentence} {entity_label or ''}"
        if any(token in normalized or token in (entity_label or "") for token in ("医生", "医院", "军医")):
            hints.append("medical")
        if any(token in normalized or token in (entity_label or "") for token in ("记者", "媒体", "叙述者")):
            hints.append("media")
        if any(token in normalized or token in (entity_label or "") for token in ("教授", "学者", "研究")):
            hints.append("scholar")
        if any(token in normalized or token in (entity_label or "") for token in ("皇帝", "官员", "政府")):
            hints.append("government")
        if any(token in normalized or token in (entity_label or "") for token in ("活动家", "代表", "支持者", "反对者", "牧羊女")):
            hints.append("activist")
        if any(token in normalized or token in (entity_label or "") for token in ("奶妈",)):
            hints.append("caregiver")
        if any(token in sentence for token in ("创办", "创立", "成立")):
            hints.append("founder")
        if any(token in sentence for token in ("加入", "任职", "担任", "产品经理", "员工")):
            hints.append("employee")
        if any(token in normalized or token in reference for token in ("作家", "作者", "创作", "发表", "文学大师")):
            hints.append("author")
        return tuple(dict.fromkeys(hints))

    def _allow_seed_candidate(self, normalized: str, category: str) -> bool:
        if category == "person":
            if re.search(r"(普通|路人|村民|士兵|成员|代表|用户|民众|信徒|家族|群体|一家)$", normalized):
                return False
            return self._looks_like_explicit_person(normalized)
        return self.normalizer.is_valid(normalized, category)

    def _looks_like_explicit_person(self, normalized: str) -> bool:
        value = self.normalizer.normalize(normalized)
        if not value or len(value) < 2 or len(value) > 10:
            return False
        if value in self.normalizer.STOPWORDS or value in self.normalizer.ROLE_TOKENS:
            return False
        if any(term in value for term in self.normalizer.META_TERMS):
            return False
        if "的" in value and len(value) > 4:
            return False
        if re.search(r"(路人|村民|士兵|民众|信徒|家族|群体|一家|地块|时代|常识|公正|虔诚|治愈|强加|周旋|章鱼|房屋|方式|关系)$", value):
            return False
        if self.normalizer.looks_like_person(value):
            return True
        return bool(re.fullmatch(r"[\u4e00-\u9fff·]{3,8}", value))
