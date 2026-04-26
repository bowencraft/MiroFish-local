from __future__ import annotations

from .alias_resolution import resolve_entity_aliases
from .quality_rules import filter_noisy_entities
from .prompts import build_document_normalization_prompt
from .profiles import resolve_extraction_profile


class BatchQwenChineseNormalizer:
    def __init__(
        self,
        llm_client,
        *,
        max_doc_chars: int = 12000,
        max_candidates: int = 120,
        relation_enhancement_enabled: bool = True,
        fallback_mode: str = "local",
    ):
        self._llm_client = llm_client
        self._max_doc_chars = max_doc_chars
        self._max_candidates = max_candidates
        self._relation_enhancement_enabled = relation_enhancement_enabled
        self._fallback_mode = fallback_mode

    def normalize(self, candidates, ontology):
        payload = self._truncate_candidates(candidates)
        prompt = build_document_normalization_prompt(payload, ontology)
        try:
            response = self._llm_client.complete_json(prompt)
            if not isinstance(response, dict):
                raise ValueError("LLM response is not a JSON object")
            return self._merge_fallback_payload(payload, response)
        except Exception:
            if self._fallback_mode == "drop":
                return {"entities": [], "events": [], "relations": [], "relation_candidates": []}
            return self._local_fallback(payload)

    def _truncate_candidates(self, candidates: dict) -> dict:
        payload = dict(candidates)
        payload["entities"] = list((candidates.get("entities") or []))[: self._max_candidates]
        payload["events"] = list((candidates.get("events") or []))[: self._max_candidates]
        payload["relation_candidates"] = list((candidates.get("relation_candidates") or []))[: self._max_candidates]
        text = str(candidates.get("text", ""))
        if text:
            payload["text"] = text[: self._max_doc_chars]
        return payload

    def _local_fallback(self, candidates: dict) -> dict:
        normalized = dict(candidates)
        entities = list(normalized.get("entities", []) or [])
        events = list(normalized.get("events", []) or [])
        profile = resolve_extraction_profile("", explicit_profile=normalized.get("profile"))
        normalized["entities"] = filter_noisy_entities(resolve_entity_aliases(entities, profile=profile))
        normalized["events"] = filter_noisy_entities(events)
        if normalized.get("relations"):
            return normalized
        relation_candidates = normalized.get("relation_candidates", []) or []
        normalized["relations"] = [
            {
                "source": candidate["source"],
                "target": candidate["target"],
                "relation_type": candidate["relation_type"],
                "fact": candidate.get("evidence_text", ""),
                "evidence_text": candidate.get("evidence_text", ""),
            }
            for candidate in relation_candidates
            if self._relation_enhancement_enabled or candidate.get("relation_type") != "RELATED_TO"
        ]
        return normalized

    def _merge_fallback_payload(self, candidates: dict, response: dict) -> dict:
        merged = self._local_fallback(candidates)
        for key in ("entities", "events", "relation_candidates", "relations"):
            if isinstance(response.get(key), list):
                merged[key] = response[key]
        return merged
