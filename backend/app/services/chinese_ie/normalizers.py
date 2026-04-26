from __future__ import annotations

from .alias_resolution import resolve_entity_aliases
from .batch_normalizers import BatchQwenChineseNormalizer
from .quality_rules import filter_noisy_entities
from .profiles import resolve_extraction_profile

class PassThroughChineseNormalizer:
    def normalize(self, candidates, ontology):
        del ontology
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
        ]
        normalized.setdefault("events", [])
        return normalized


class QwenChineseNormalizer:
    def __init__(self, llm_client):
        self._delegate = BatchQwenChineseNormalizer(llm_client)

    def normalize(self, candidates, ontology):
        return self._delegate.normalize(candidates, ontology)
