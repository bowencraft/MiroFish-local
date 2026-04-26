from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ChineseEntityRecord:
    id: str
    name: str
    entity_type: str
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ChineseRelationRecord:
    source: str
    target: str
    relation_type: str
    fact: str
    evidence_text: str
    edge_id: str | None = None


@dataclass(frozen=True, slots=True)
class ChineseIEPayload:
    entities: list[ChineseEntityRecord] = field(default_factory=list)
    relations: list[ChineseRelationRecord] = field(default_factory=list)
