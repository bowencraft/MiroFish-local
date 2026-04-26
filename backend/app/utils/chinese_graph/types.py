"""Structured types used by the Chinese graph extractor."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ChineseEntityCandidate:
    """A normalized entity mention extracted from Chinese text."""

    raw_name: str
    canonical_name: str
    category: str
    sentence: str
    aliases: tuple[str, ...] = field(default_factory=tuple)
    role_hints: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ChineseRelationCandidate:
    """A structured relation mention grounded to one evidence sentence."""

    relation_name: str
    source_name: str
    target_name: str
    source_category: str
    target_category: str
    evidence: str
    confidence: float = 1.0
