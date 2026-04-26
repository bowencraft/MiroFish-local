"""Map coarse Chinese extraction categories to project ontology labels."""

from __future__ import annotations

from typing import Any

from .types import ChineseEntityCandidate, ChineseRelationCandidate


class ChineseOntologyMapper:
    """Resolve extractor categories and relations against current ontology."""

    def __init__(
        self,
        entity_types: dict[str, Any] | None = None,
        edge_types: dict[str, Any] | None = None,
        edge_type_map: dict[tuple[str, str], list[str]] | None = None,
    ):
        self.entity_types = entity_types or {}
        self.edge_types = edge_types or {}
        self.edge_type_map = edge_type_map or {}

    @property
    def available_entity_labels(self) -> set[str]:
        return set(self.entity_types.keys())

    @property
    def available_edge_labels(self) -> set[str]:
        return set(self.edge_types.keys())

    def map_entity_label(self, candidate: ChineseEntityCandidate) -> str | None:
        if not self.entity_types:
            if candidate.category == "person":
                return "Person"
            if candidate.category == "organization":
                return "Organization"
            return None

        if candidate.category == "location":
            return self._find_first_matching_entity(("Location", "City", "Place", "Region"))

        if candidate.category == "organization":
            return (
                self._entity_label_for_organization(candidate)
                or self._find_first_matching_entity(("Organization", "Company", "Group"))
            )

        if candidate.category == "person":
            return (
                self._entity_label_for_person(candidate)
                or self._find_first_matching_entity(("Person", "PublicFigure", "Individual"))
            )

        return None

    def map_relation_name(
        self,
        relation: ChineseRelationCandidate,
        source_label: str,
        target_label: str,
    ) -> str | None:
        if not self.edge_types:
            return relation.relation_name

        if relation.relation_name not in self.available_edge_labels:
            fallback = "RELATED_TO" if "RELATED_TO" in self.available_edge_labels else None
            if fallback is None:
                return None
            relation_name = fallback
        else:
            relation_name = relation.relation_name

        allowed_pairs = self.edge_type_map.get((source_label, target_label))
        if allowed_pairs and relation_name in allowed_pairs:
            return relation_name

        entity_pairs = self.edge_type_map.get(("Entity", "Entity"))
        if entity_pairs and relation_name in entity_pairs:
            return relation_name

        if not self.edge_type_map:
            return relation_name

        if relation_name in self.available_edge_labels:
            return relation_name

        return None

    def _entity_label_for_person(self, candidate: ChineseEntityCandidate) -> str | None:
        name = candidate.canonical_name
        hints = set(candidate.role_hints)
        if "author" in hints or any(token in name for token in ("作家", "作者")):
            return self._find_first_matching_entity(("Author", "Writer", "Poet", "Person"))
        if "founder" in hints:
            return self._find_first_matching_entity(("CompanyFounder", "Founder", "PublicFigure", "Person"))
        if "employee" in hints:
            return self._find_first_matching_entity(("CompanyEmployee", "Employee", "Technician", "Person"))
        if any(token in name for token in ("医生", "医师")) or "medical" in hints:
            return self._find_first_matching_entity(("MedicalExpert", "Doctor"))
        if any(token in name for token in ("记者", "编辑")) or "media" in hints:
            return self._find_first_matching_entity(("Journalist", "Reporter"))
        if any(token in name for token in ("教授", "学者", "研究员", "院长")) or "scholar" in hints:
            return self._find_first_matching_entity(("Scholar", "Professor", "Academic"))
        if any(token in name for token in ("皇帝", "官员", "执政官")) or "government" in hints:
            return self._find_first_matching_entity(("GovernmentOfficial", "Official"))
        if any(token in name for token in ("子爵", "伯爵", "侯爵", "领主")):
            return self._find_first_matching_entity(("PublicFigure", "Leader"))
        if any(token in name for token in ("奶妈",)) or "caregiver" in hints:
            return self._find_first_matching_entity(("Caregiver",))
        if any(token in name for token in ("首领", "长老")):
            return self._find_first_matching_entity(("ReligiousLeader", "CommunityLeader", "Leader"))
        if "activist" in hints or any(token in name for token in ("代表",)):
            return self._find_first_matching_entity(("CivilActivist", "Activist"))
        return self._find_first_matching_entity(("Person", "PublicFigure", "Individual"))

    def _entity_label_for_organization(self, candidate: ChineseEntityCandidate) -> str | None:
        name = candidate.canonical_name
        if any(token in name for token in ("大学", "学院", "学校")):
            return self._find_first_matching_entity(("University", "School"))
        if any(token in name for token in ("医院",)):
            return self._find_first_matching_entity(("Hospital", "MedicalOrganization"))
        if any(token in name for token in ("媒体", "报社", "电视台", "出版社", "平台")):
            return self._find_first_matching_entity(("MediaOutlet", "NewsMedia", "Publisher", "Platform"))
        if any(token in name for token in ("政府", "委员会")):
            return self._find_first_matching_entity(("GovernmentAgency", "GovernmentBody", "Organization"))
        if any(token in name for token in ("科技", "公司", "集团", "资本", "银行")):
            return self._find_first_matching_entity(("TechnologyCompany", "Company", "InvestmentFirm", "Organization"))
        return self._find_first_matching_entity(("Organization", "Company", "Group"))

    def _find_first_matching_entity(self, keywords: tuple[str, ...]) -> str | None:
        for keyword in keywords:
            for entity_label in self.available_entity_labels:
                if keyword.lower() in entity_label.lower():
                    return entity_label
        return None
