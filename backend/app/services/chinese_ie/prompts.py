from __future__ import annotations


def build_document_normalization_prompt(candidates: dict, ontology: dict) -> str:
    return (
        "Document-level normalization and relation enhancement\n"
        "Normalize the following Chinese graph extraction candidates into canonical entities, relations, and events.\n"
        "Requirements:\n"
        "- Merge aliases and noisy duplicates.\n"
        "- Prefer explicit relations over RELATED_TO when evidence supports it.\n"
        "- Keep relation evidence_text short and grounded in the document.\n"
        "- Return JSON with keys: entities, events, relation_candidates, relations.\n"
        f"Ontology: {ontology}\n"
        f"Candidates: {candidates}"
    )


def build_schema_judge_prompt(payload: dict, ontology: dict) -> str:
    return (
        "Document-level schema judgment\n"
        "Return JSON only.\n"
        "Validate the following normalized graph payload against the ontology.\n"
        f"Ontology: {ontology}\n"
        f"Payload: {payload}"
    )
