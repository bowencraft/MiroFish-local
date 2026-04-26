from __future__ import annotations

from .fallbacks import HeuristicChineseGraphFallback
from .llm_extractors import LLMStructuredCandidateExtractor
from .profiles import resolve_extraction_profile
from .relation_candidates import extract_relation_candidates
from .relation_merger import merge_candidate_payloads
from .specialized_extractors import (
    ArtifactExtractor,
    ConceptExtractor,
    EventExtractor,
    OrganizationExtractor,
    PersonExtractor,
    PlaceExtractor,
    RoleExtractor,
    TimeExtractor,
    TitleExtractor,
)
from ..text_processor import TextProcessor


def _build_taskflow(model_name: str, task_path: str | None):
    from paddlenlp import Taskflow

    schema = ["人物", "组织", "地点", "事件"]
    kwargs = {"schema": schema, "model": model_name}
    if task_path:
        kwargs["task_path"] = task_path
    return Taskflow("information_extraction", **kwargs)


def _paddle_entity_type(label: str) -> str:
    return {
        "人物": "person",
        "组织": "organization",
        "地点": "place",
        "事件": "event",
    }.get(label, "entity")


def _dedupe_by_id(items: list[dict]) -> list[dict]:
    seen = {}
    for item in items:
        item_id = item.get("id") or f"{item.get('entity_type', 'entity')}:{item.get('name', '')}"
        seen[item_id] = item
    return list(seen.values())


class PaddleUICandidateExtractor:
    """Profile-aware candidate extractor that can merge local, paddle, and LLM candidates."""

    def __init__(
        self,
        model_name: str,
        task_path: str | None,
        window_chars: int = 600,
        *,
        llm_client=None,
        explicit_profile: str | None = None,
        structured_extraction_enabled: bool = True,
        paddle_enabled: bool = True,
    ):
        self._model_name = model_name
        self._task_path = task_path
        self._window_chars = max(window_chars, 200)
        self._llm_extractor = (
            LLMStructuredCandidateExtractor(llm_client)
            if llm_client is not None and structured_extraction_enabled
            else None
        )
        self._explicit_profile = explicit_profile
        self._paddle_enabled = paddle_enabled
        self._fallback = HeuristicChineseGraphFallback()
        self._local_extractors = (
            PersonExtractor(),
            PlaceExtractor(),
            OrganizationExtractor(),
            TitleExtractor(),
            EventExtractor(),
            RoleExtractor(),
            ArtifactExtractor(),
            TimeExtractor(),
            ConceptExtractor(),
        )

    def extract(self, text, ontology):
        profile = resolve_extraction_profile(text, explicit_profile=self._explicit_profile)
        local_payload = self._extract_local_candidates(text, ontology, profile)

        paddle_payload = {"entities": [], "events": [], "relation_candidates": []}
        if self._paddle_enabled:
            try:
                paddle_payload = self._extract_paddle_candidates(text)
            except Exception:
                paddle_payload = {"entities": [], "events": [], "relation_candidates": []}

        merged_local = merge_candidate_payloads(local_payload, paddle_payload, ontology=ontology, profile=profile)
        llm_payload = None
        if self._llm_extractor is not None:
            llm_payload = self._llm_extractor.extract(
                text=text,
                ontology=ontology,
                profile=profile,
                local_candidates=merged_local,
            )
        payload = merge_candidate_payloads(merged_local, llm_payload, ontology=ontology, profile=profile)
        payload["profile"] = profile.name
        return payload

    def _extract_local_candidates(self, text: str, ontology: dict, profile) -> dict:
        entities = []
        events = []
        for extractor in self._local_extractors:
            extracted = extractor.extract(text, profile)
            if extractor.__class__.__name__ == "EventExtractor":
                events.extend(extracted)
            else:
                entities.extend(extracted)
        entities = _dedupe_by_id(entities)
        events = _dedupe_by_id(events)
        relation_candidates = extract_relation_candidates(
            text,
            ontology,
            {"entities": entities, "events": events},
            profile=profile,
        )
        return {
            "entities": entities,
            "events": events,
            "relation_candidates": relation_candidates,
        }

    def _extract_paddle_candidates(self, text: str) -> dict:
        taskflow = _build_taskflow(self._model_name, self._task_path)
        chunks = TextProcessor.split_text(text, chunk_size=self._window_chars, overlap=60)
        entities = []
        events = []
        for chunk in chunks or [text]:
            result = taskflow(chunk)
            payload = result[0] if isinstance(result, list) and result else result or {}
            for label in ("人物", "组织", "地点"):
                entity_type = _paddle_entity_type(label)
                for item in payload.get(label, []) or []:
                    name = str(item.get("text", "")).strip()
                    if not name:
                        continue
                    entities.append(
                        {
                            "id": f"{entity_type}:{name}",
                            "name": name,
                            "entity_type": entity_type,
                            "aliases": [],
                        }
                    )
            for item in payload.get("事件", []) or []:
                name = str(item.get("text", "")).strip()
                if not name:
                    continue
                events.append(
                    {
                        "id": f"event:{name}",
                        "name": name,
                        "entity_type": "event",
                        "aliases": [],
                        "evidence_text": chunk,
                    }
                )
        return {
            "entities": _dedupe_by_id(entities),
            "events": _dedupe_by_id(events),
            "relation_candidates": [],
        }


__all__ = ["HeuristicChineseGraphFallback", "PaddleUICandidateExtractor"]
