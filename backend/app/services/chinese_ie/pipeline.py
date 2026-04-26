from __future__ import annotations

from .document_assembler import ChineseGraphDocumentAssembler
from .relation_cleanup import build_clean_payload


class ChineseIEPipeline:
    def __init__(self, candidate_extractor, normalizer, schema_judger=None, assembler=None):
        self._candidate_extractor = candidate_extractor
        self._normalizer = normalizer
        self._schema_judger = schema_judger
        self._assembler = assembler or ChineseGraphDocumentAssembler()

    def build_graph_document(self, request):
        candidates = self._candidate_extractor.extract(request.text, request.ontology)
        normalized = self._normalizer.normalize(candidates, request.ontology)
        normalized = build_clean_payload(request.text, request.ontology, normalized)
        if self._schema_judger is not None:
            normalized = self._schema_judger.filter(normalized, request.ontology)

        document = self._assembler.build(
            graph_id=request.graph_id,
            chunk_id=f"{request.graph_id}_chunk_1",
            text=request.text,
            payload=normalized,
        )
        documents = [document]
        return {
            "documents": documents,
            "nodes": list(document.entities),
            "edges": list(document.relations),
        }
