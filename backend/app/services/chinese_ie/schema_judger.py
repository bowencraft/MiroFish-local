from __future__ import annotations

from .prompts import build_schema_judge_prompt


class PassThroughSchemaJudger:
    def filter(self, normalized, ontology):
        del ontology
        return normalized


class QwenSchemaJudger:
    def __init__(self, llm_client):
        self._llm_client = llm_client

    def filter(self, normalized, ontology):
        prompt = build_schema_judge_prompt(normalized, ontology)
        try:
            result = self._llm_client.complete_json(prompt)
        except Exception:
            return normalized
        return result if isinstance(result, dict) else normalized
