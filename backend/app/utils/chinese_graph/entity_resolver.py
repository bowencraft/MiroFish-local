"""LLM-assisted entity canonicalization and alias merging for Chinese graph extraction."""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass
from typing import Any

from ..llm_client import LLMClient
from .types import ChineseEntityCandidate

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LLMEntityResolverSettings:
    enabled: bool
    max_candidates: int = 40
    max_aliases_per_entity: int = 8
    temperature: float = 0.0
    max_tokens: int = 4096
    timeout_seconds: float = 20.0


class LLMEntityResolver:
    """Use an LLM to merge duplicate mentions and normalize aliases into canonical entities."""

    def __init__(
        self,
        *,
        settings: LLMEntityResolverSettings,
        entity_types: dict[str, Any] | None = None,
    ):
        self.settings = settings
        self.entity_types = entity_types or {}
        self.client = LLMClient() if settings.enabled else None
        self.seed_names_by_category = self._build_seed_names_by_category()

    def resolve(self, candidates: list[ChineseEntityCandidate]) -> list[ChineseEntityCandidate]:
        candidates = self._premerge_by_longer_names(candidates)
        if not self.settings.enabled or self.client is None or len(candidates) <= 1:
            return candidates

        resolved: list[ChineseEntityCandidate] = []
        for category in ("person", "organization", "location"):
            category_candidates = [candidate for candidate in candidates if candidate.category == category]
            if not category_candidates:
                continue

            if len(category_candidates) > self.settings.max_candidates:
                logger.info(
                    "Skip LLM entity resolution for category=%s because candidate_count=%s exceeds max=%s",
                    category,
                    len(category_candidates),
                    self.settings.max_candidates,
                )
                resolved.extend(category_candidates)
                continue

            try:
                resolved.extend(self._resolve_category(category, category_candidates))
            except Exception:
                logger.exception("LLM entity resolution failed for category=%s; fallback to raw candidates", category)
                resolved.extend(category_candidates)

        if not resolved:
            return candidates
        return resolved

    def _resolve_category(
        self,
        category: str,
        candidates: list[ChineseEntityCandidate],
    ) -> list[ChineseEntityCandidate]:
        payload = [
            {
                "id": str(index),
                "raw_name": candidate.raw_name,
                "canonical_name": candidate.canonical_name,
                "sentence": candidate.sentence[:240],
                "role_hints": list(candidate.role_hints),
            }
            for index, candidate in enumerate(candidates, start=1)
        ]

        messages = [
            {
                "role": "system",
                "content": self._system_prompt(category),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "category": category,
                        "ontology_hints": self._ontology_hints(category),
                        "candidates": payload,
                    },
                    ensure_ascii=False,
                ),
            },
        ]

        result_holder: dict[str, Any] = {}
        error_holder: dict[str, BaseException] = {}

        def _worker() -> None:
            try:
                result_holder["response"] = self.client.chat_json(
                    messages,
                    self.settings.temperature,
                    self.settings.max_tokens,
                )
            except BaseException as exc:  # pragma: no cover - propagated after join
                error_holder["error"] = exc

        thread = threading.Thread(target=_worker, daemon=True, name=f"llm-entity-resolve-{category}")
        thread.start()
        thread.join(timeout=self.settings.timeout_seconds)
        if thread.is_alive():
            raise TimeoutError(
                f"LLM entity resolution timed out after {self.settings.timeout_seconds:.1f}s for category={category}"
            )
        if "error" in error_holder:
            raise error_holder["error"]
        response = result_holder["response"]
        return self._parse_resolution_response(category, candidates, response)

    def _parse_resolution_response(
        self,
        category: str,
        candidates: list[ChineseEntityCandidate],
        response: dict[str, Any],
    ) -> list[ChineseEntityCandidate]:
        candidate_map = {str(index): candidate for index, candidate in enumerate(candidates, start=1)}
        resolved_entities = response.get("entities", [])
        if not isinstance(resolved_entities, list):
            raise ValueError(f"LLM entity resolution returned invalid entities payload: {response}")

        merged: list[ChineseEntityCandidate] = []
        consumed_ids: set[str] = set()

        for entity in resolved_entities:
            if not isinstance(entity, dict):
                continue

            source_ids = [str(item) for item in entity.get("source_ids", []) if str(item) in candidate_map]
            if not source_ids:
                continue

            consumed_ids.update(source_ids)
            source_candidates = [candidate_map[source_id] for source_id in source_ids]
            preferred_name = (entity.get("canonical_name") or "").strip()
            canonical_name = preferred_name or self._choose_fallback_name(source_candidates)

            aliases: list[str] = []
            for source in source_candidates:
                for alias in (source.raw_name, source.canonical_name, *source.aliases):
                    alias = alias.strip()
                    if alias and alias != canonical_name and alias not in aliases:
                        aliases.append(alias)

            llm_aliases = entity.get("aliases", [])
            if isinstance(llm_aliases, list):
                for alias in llm_aliases:
                    alias = str(alias).strip()
                    if alias and alias != canonical_name and alias not in aliases:
                        aliases.append(alias)

            role_hints: list[str] = []
            for source in source_candidates:
                for hint in source.role_hints:
                    if hint not in role_hints:
                        role_hints.append(hint)

            merged.append(
                ChineseEntityCandidate(
                    raw_name=source_candidates[0].raw_name,
                    canonical_name=canonical_name,
                    category=category,
                    sentence=self._choose_sentence(source_candidates),
                    aliases=tuple(aliases[: self.settings.max_aliases_per_entity]),
                    role_hints=tuple(role_hints),
                )
            )

        for candidate_id, candidate in candidate_map.items():
            if candidate_id not in consumed_ids:
                merged.append(candidate)

        deduped: dict[tuple[str, str], ChineseEntityCandidate] = {}
        for candidate in merged:
            key = (candidate.canonical_name, candidate.category)
            existing = deduped.get(key)
            if existing is None:
                deduped[key] = candidate
                continue
            merged_aliases = list(existing.aliases)
            for alias in candidate.aliases:
                if alias not in merged_aliases and alias != existing.canonical_name:
                    merged_aliases.append(alias)
            merged_hints = list(existing.role_hints)
            for hint in candidate.role_hints:
                if hint not in merged_hints:
                    merged_hints.append(hint)
            deduped[key] = ChineseEntityCandidate(
                raw_name=existing.raw_name,
                canonical_name=existing.canonical_name,
                category=existing.category,
                sentence=self._choose_sentence([existing, candidate]),
                aliases=tuple(merged_aliases[: self.settings.max_aliases_per_entity]),
                role_hints=tuple(merged_hints),
            )

        return list(deduped.values())

    def _system_prompt(self, category: str) -> str:
        return (
            "你是中文知识图谱中的实体归一助手。"
            "你的任务是把同一实体的不同写法、简称、带头衔版本、残缺版本合并成一个规范实体。"
            "不要创造输入里不存在的新实体，不要修改实体类别。"
            "优先保留更完整、歧义更小、适合知识图谱节点命名的 canonical_name。"
            "输出必须是 JSON 对象，并包含 entities 字段。"
            "每个 entity 对象必须包含 canonical_name、aliases、source_ids。"
            f"当前只处理 category={category}。"
        )

    def _ontology_hints(self, category: str) -> list[dict[str, Any]]:
        hints: list[dict[str, Any]] = []
        for entity_label, model in self.entity_types.items():
            label_lower = entity_label.lower()
            if category == "person" and any(
                token in label_lower for token in ("person", "founder", "employee", "expert", "journal", "official", "leader", "caregiver", "activist")
            ):
                hints.append({"label": entity_label, "examples": list(getattr(model, "examples", []) or [])[:5]})
            if category == "organization" and any(
                token in label_lower for token in ("organization", "company", "group", "agency", "media", "platform", "hospital", "school", "university")
            ):
                hints.append({"label": entity_label, "examples": list(getattr(model, "examples", []) or [])[:5]})
            if category == "location" and any(token in label_lower for token in ("location", "city", "region", "place")):
                hints.append({"label": entity_label, "examples": list(getattr(model, "examples", []) or [])[:5]})
        return hints[:12]

    def _choose_fallback_name(self, candidates: list[ChineseEntityCandidate]) -> str:
        ordered = sorted(candidates, key=lambda item: (len(item.canonical_name), len(item.raw_name)), reverse=True)
        return ordered[0].canonical_name

    def _choose_sentence(self, candidates: list[ChineseEntityCandidate]) -> str:
        informative = sorted(
            candidates,
            key=lambda item: (item.sentence == "ontology_example", len(item.sentence)),
        )
        return informative[0].sentence if informative else ""

    def _build_seed_names_by_category(self) -> dict[str, set[str]]:
        mapping = {"person": set(), "organization": set(), "location": set()}
        for entity_label, model in self.entity_types.items():
            lowered = entity_label.lower()
            if any(
                token in lowered
                for token in ("company", "organization", "group", "agency", "media", "publisher", "club", "university")
            ):
                category = "organization"
            elif any(token in lowered for token in ("location", "city", "region", "place")):
                category = "location"
            else:
                category = "person"
            for example in getattr(model, "examples", []) or []:
                example = str(example).strip()
                if example:
                    mapping[category].add(example)
        return mapping

    def _premerge_by_longer_names(self, candidates: list[ChineseEntityCandidate]) -> list[ChineseEntityCandidate]:
        merged: dict[tuple[str, str], ChineseEntityCandidate] = {}
        ordered = sorted(candidates, key=lambda item: len(item.canonical_name), reverse=True)

        for candidate in ordered:
            replacement = self._best_long_name(candidate, ordered)
            if replacement is None:
                key = (candidate.canonical_name, candidate.category)
                existing = merged.get(key)
                if existing is None:
                    merged[key] = candidate
                else:
                    aliases = list(existing.aliases)
                    for alias in candidate.aliases:
                        if alias not in aliases and alias != existing.canonical_name:
                            aliases.append(alias)
                    merged[key] = ChineseEntityCandidate(
                        raw_name=existing.raw_name,
                        canonical_name=existing.canonical_name,
                        category=existing.category,
                        sentence=self._choose_sentence([existing, candidate]),
                        aliases=tuple(aliases[: self.settings.max_aliases_per_entity]),
                        role_hints=tuple(dict.fromkeys([*existing.role_hints, *candidate.role_hints])),
                    )
                continue

            key = (replacement.canonical_name, replacement.category)
            existing = merged.get(key)
            extra_aliases = [
                alias
                for alias in (candidate.raw_name, candidate.canonical_name, *candidate.aliases)
                if alias and alias != replacement.canonical_name
            ]
            if existing is None:
                merged[key] = ChineseEntityCandidate(
                    raw_name=replacement.raw_name,
                    canonical_name=replacement.canonical_name,
                    category=replacement.category,
                    sentence=self._choose_sentence([replacement, candidate]),
                    aliases=tuple(dict.fromkeys([*replacement.aliases, *extra_aliases]))[: self.settings.max_aliases_per_entity],
                    role_hints=tuple(dict.fromkeys([*replacement.role_hints, *candidate.role_hints])),
                )
                continue

            merged[key] = ChineseEntityCandidate(
                raw_name=existing.raw_name,
                canonical_name=existing.canonical_name,
                category=existing.category,
                sentence=self._choose_sentence([existing, candidate]),
                aliases=tuple(
                    dict.fromkeys([*existing.aliases, *extra_aliases])
                )[: self.settings.max_aliases_per_entity],
                role_hints=tuple(dict.fromkeys([*existing.role_hints, *candidate.role_hints])),
            )

        return list(merged.values())

    def _best_long_name(
        self,
        candidate: ChineseEntityCandidate,
        ordered_candidates: list[ChineseEntityCandidate],
    ) -> ChineseEntityCandidate | None:
        name = candidate.canonical_name
        if len(name) >= 4:
            return None

        for other in ordered_candidates:
            if other.category != candidate.category:
                continue
            if other.canonical_name == name:
                continue
            if len(other.canonical_name) <= len(name):
                continue
            if name not in other.canonical_name:
                continue
            if len(other.canonical_name) - len(name) > 3:
                continue
            if other.sentence != "ontology_example" and other.canonical_name not in candidate.sentence:
                continue
            return other

        for seed_name in sorted(self.seed_names_by_category.get(candidate.category, set()), key=len, reverse=True):
            if len(seed_name) <= len(name):
                continue
            if name in seed_name and len(seed_name) - len(name) <= 3:
                return ChineseEntityCandidate(
                    raw_name=seed_name,
                    canonical_name=seed_name,
                    category=candidate.category,
                    sentence=candidate.sentence,
                    aliases=(name,),
                    role_hints=candidate.role_hints,
                )

        return None
