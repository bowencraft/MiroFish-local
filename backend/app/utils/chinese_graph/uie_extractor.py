"""Experimental PaddleNLP UIE-backed extractor for local Graphiti runs."""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from graphiti_core.edges import EntityEdge
from graphiti_core.nodes import EntityNode

from .entity_resolver import LLMEntityResolver, LLMEntityResolverSettings
from .extractor import ChineseGraphExtractor
from .normalizer import ChineseEntityNormalizer
from .ontology_mapper import ChineseOntologyMapper
from .sentence_splitter import ChineseSentenceSplitter
from .types import ChineseEntityCandidate

logger = logging.getLogger(__name__)
_TASKFLOW_CACHE: dict[tuple[str, str, str], Any] = {}
_TASKFLOW_LOCK = threading.Lock()


@dataclass(frozen=True)
class PaddleUIESettings:
    model_name: str
    task_path: str
    window_chars: int
    llm_entity_resolution_enabled: bool = False
    llm_entity_resolution_max_candidates: int = 40
    llm_entity_resolution_max_aliases: int = 8
    llm_entity_resolution_temperature: float = 0.0
    llm_entity_resolution_max_tokens: int = 4096


class PaddleUIEGraphExtractor:
    """Use PaddleNLP UIE for entity extraction and heuristic rules for edges."""

    ENTITY_SCHEMA = ["人物", "组织", "地点"]

    def __init__(
        self,
        *,
        entity_types: dict[str, Any] | None = None,
        edge_types: dict[str, Any] | None = None,
        edge_type_map: dict[tuple[str, str], list[str]] | None = None,
        settings: PaddleUIESettings,
    ):
        self.settings = settings
        self.normalizer = ChineseEntityNormalizer()
        self.mapper = ChineseOntologyMapper(entity_types, edge_types, edge_type_map)
        self.splitter = ChineseSentenceSplitter()
        self.heuristic_extractor = ChineseGraphExtractor(
            entity_types=entity_types,
            edge_types=edge_types,
            edge_type_map=edge_type_map,
        )
        self.entity_resolver = LLMEntityResolver(
            settings=LLMEntityResolverSettings(
                enabled=settings.llm_entity_resolution_enabled,
                max_candidates=settings.llm_entity_resolution_max_candidates,
                max_aliases_per_entity=settings.llm_entity_resolution_max_aliases,
                temperature=settings.llm_entity_resolution_temperature,
                max_tokens=settings.llm_entity_resolution_max_tokens,
            ),
            entity_types=entity_types,
        )
        self.seed_candidates = self._build_seed_candidates(entity_types or {})

    def extract_nodes(
        self,
        *,
        text: str,
        group_id: str,
        created_at: datetime,
    ) -> list[EntityNode]:
        candidate_map: dict[tuple[str, str], ChineseEntityCandidate] = {}

        for candidate in self.seed_candidates:
            if candidate.canonical_name in text:
                candidate_map[(candidate.canonical_name, candidate.category)] = candidate

        for window in self._iter_windows(text):
            for candidate in self._extract_candidates_from_window(window):
                candidate_map[(candidate.canonical_name, candidate.category)] = candidate

        resolved_candidates = self.entity_resolver.resolve(list(candidate_map.values()))

        nodes: list[EntityNode] = []
        for candidate in resolved_candidates:
            label = self.mapper.map_entity_label(candidate)
            if label is None:
                continue
            nodes.append(
                EntityNode(
                    name=candidate.canonical_name,
                    group_id=group_id,
                    labels=[label],
                    created_at=created_at,
                    summary="",
                    attributes={
                        "entity_category": candidate.category,
                        "source_sentence": candidate.sentence,
                        "source_method": "paddlenlp_uie",
                        "aliases": list(candidate.aliases),
                        "role_hints": list(candidate.role_hints),
                    },
                )
            )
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
        return self.heuristic_extractor.extract_edges(
            text=text,
            group_id=group_id,
            created_at=created_at,
            episode_uuid=episode_uuid,
            valid_at=valid_at,
            nodes=nodes,
        )

    def _taskflow(self):
        cache_key = (
            self.settings.model_name,
            self.settings.task_path,
            json.dumps(self.ENTITY_SCHEMA, ensure_ascii=False),
        )
        with _TASKFLOW_LOCK:
            cached = _TASKFLOW_CACHE.get(cache_key)
            if cached is not None:
                return cached

            task_path = Path(self.settings.task_path).expanduser()
            home_dir = task_path.parent / ".mirofish-uie-home"
            cache_dir = home_dir / ".cache"
            paddle_dir = cache_dir / "paddle"
            cache_dir.mkdir(parents=True, exist_ok=True)
            paddle_dir.mkdir(parents=True, exist_ok=True)
            os.environ["HOME"] = str(home_dir)
            os.environ["XDG_CACHE_HOME"] = str(cache_dir)
            os.environ["PADDLE_HOME"] = str(paddle_dir)

            from paddlenlp import Taskflow

            taskflow = Taskflow(
                "information_extraction",
                schema=self.ENTITY_SCHEMA,
                model=self.settings.model_name,
                task_path=self.settings.task_path,
            )
            _TASKFLOW_CACHE[cache_key] = taskflow
            return taskflow

    def _iter_windows(self, text: str) -> list[str]:
        sentences = self.splitter.split(text)
        if not sentences:
            return []

        windows: list[str] = []
        current = ""
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            if not current:
                current = sentence
                continue
            if len(current) + len(sentence) + 1 <= self.settings.window_chars:
                current = f"{current}\n{sentence}"
                continue
            windows.append(current)
            current = sentence

        if current:
            windows.append(current)
        return windows

    def _extract_candidates_from_window(self, window: str) -> list[ChineseEntityCandidate]:
        results = self._taskflow()(window)
        if not results:
            return []

        candidates: list[ChineseEntityCandidate] = []
        payload = results[0] if isinstance(results, list) else results
        for schema_name, category in (("人物", "person"), ("组织", "organization"), ("地点", "location")):
            for item in payload.get(schema_name, []) or []:
                raw_text = item.get("text", "")
                normalized = self.normalizer.normalize(raw_text)
                inferred_category = self.normalizer.infer_category(normalized)
                resolved_category = inferred_category if inferred_category != "unknown" else category
                if not self.normalizer.is_valid(normalized, resolved_category):
                    continue
                sentence = self._context_sentence_for_candidate(raw_text, window)
                candidates.append(
                    ChineseEntityCandidate(
                        raw_name=raw_text,
                        canonical_name=normalized,
                        category=resolved_category,
                        sentence=sentence,
                        role_hints=self._role_hints(normalized, sentence, category=resolved_category),
                    )
                )
        return candidates

    def _build_seed_candidates(
        self,
        entity_types: dict[str, Any],
    ) -> list[ChineseEntityCandidate]:
        candidates: list[ChineseEntityCandidate] = []
        seen: set[tuple[str, str]] = set()
        for label, model in entity_types.items():
            category = self._category_from_label(label)
            for example in getattr(model, "examples", []) or []:
                normalized = self.normalizer.normalize(example)
                if not self.normalizer.is_valid(normalized, category):
                    continue
                key = (normalized, category)
                if key in seen:
                    continue
                seen.add(key)
                candidates.append(
                    ChineseEntityCandidate(
                        raw_name=example,
                        canonical_name=normalized,
                        category=category,
                        sentence="ontology_example",
                        role_hints=self._role_hints(normalized, example, label, category=category),
                    )
                )
        return candidates

    def _category_from_label(self, entity_label: str) -> str:
        lowered = entity_label.lower()
        if any(
            token in lowered
            for token in ("company", "organization", "agency", "media", "university", "school", "hospital", "firm")
        ):
            return "organization"
        if any(token in lowered for token in ("location", "place", "city", "region")):
            return "location"
        return "person"

    def _role_hints(
        self,
        normalized: str,
        sentence: str,
        entity_label: str | None = None,
        category: str | None = None,
    ) -> tuple[str, ...]:
        reference = f"{sentence} {entity_label or ''}"
        hints: list[str] = []
        if category == "organization":
            return ()
        if any(token in normalized or token in reference for token in ("医生", "军医", "医院")):
            hints.append("medical")
        if any(token in normalized or token in reference for token in ("记者", "媒体", "叙述者")):
            hints.append("media")
        if any(token in normalized or token in reference for token in ("教授", "学者", "研究")):
            hints.append("scholar")
        if any(token in normalized or token in reference for token in ("皇帝", "官员", "政府")):
            hints.append("government")
        if any(token in normalized or token in reference for token in ("活动家", "代表", "牧羊女")):
            hints.append("activist")
        if any(token in normalized or token in reference for token in ("奶妈",)):
            hints.append("caregiver")
        if any(token in reference for token in ("创办", "创立", "成立")):
            hints.append("founder")
        if any(token in reference for token in ("加入", "任职", "担任", "产品经理", "员工")):
            hints.append("employee")
        return tuple(dict.fromkeys(hints))

    def _context_sentence_for_candidate(self, raw_text: str, window: str) -> str:
        raw_text = raw_text.strip()
        if not raw_text:
            return window
        for sentence in self.splitter.split(window):
            if raw_text in sentence:
                return sentence
        return window
