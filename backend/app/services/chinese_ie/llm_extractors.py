from __future__ import annotations

from .relation_schema import allowed_relation_names


class LLMStructuredCandidateExtractor:
    def __init__(self, llm_client):
        self._llm_client = llm_client

    def extract(self, *, text: str, ontology: dict, profile, local_candidates: dict) -> dict:
        prompt = self._build_prompt(text=text, ontology=ontology, profile_name=profile.name, local_candidates=local_candidates)
        try:
            payload = self._llm_client.complete_json(prompt)
        except Exception:
            return {"entities": [], "events": [], "relation_candidates": []}
        return {
            "entities": list(payload.get("entities") or []),
            "events": list(payload.get("events") or []),
            "relation_candidates": list(payload.get("relation_candidates") or []),
        }

    def _build_prompt(self, *, text: str, ontology: dict, profile_name: str, local_candidates: dict) -> str:
        class _Profile:
            name = profile_name

        relation_schema = sorted(allowed_relation_names(ontology, profile=_Profile()))
        return (
            "Extract structured candidates for a Chinese knowledge graph.\n"
            "Return JSON only.\n"
            "Keys: entities, events, relation_candidates.\n"
            "Use grounded evidence only and prefer short evidence snippets.\n"
            "Use the controlled relation schema below; map synonyms to these labels instead of inventing variants.\n"
            "Extract person, place, organization, title, event, role, artifact, time, and concept candidates when grounded.\n"
            "Prefer specific relations over RELATED_TO. Only use RELATED_TO when no specific label fits.\n"
            f"Profile: {profile_name}\n"
            f"Controlled relation schema: {relation_schema}\n"
            f"Ontology: {ontology}\n"
            f"Local candidates: {local_candidates}\n"
            f"Text:\n{text[:6000]}"
        )
