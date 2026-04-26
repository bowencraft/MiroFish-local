from __future__ import annotations

from ..graph_product.models import GraphBuildProductResult
from .runtime import GraphitiRuntimeSettings


class GraphitiIngestionAdapter:
    """Bridge adapter that keeps the contract stable while Graphiti runs separately."""

    def __init__(self, runtime_settings: GraphitiRuntimeSettings, fallback_ingestion_service):
        self._runtime_settings = runtime_settings
        self._fallback = fallback_ingestion_service

    def persist_graph_document(self, *, graph_id: str, graph_name: str, graph_document: dict, ontology: dict):
        if self._runtime_settings.can_execute():
            result = self._runtime_settings.execute(
                {
                    "action": "persist_graph_document",
                    "graph_id": graph_id,
                    "graph_name": graph_name,
                    "graph_document": graph_document,
                    "ontology": ontology,
                    "runtime": {
                        "uri": self._runtime_settings.uri,
                        "database": self._runtime_settings.database,
                        "llm_model": self._runtime_settings.llm_model,
                        "state_file": self._runtime_settings.state_file,
                    },
                }
            )
            return self._to_product_result(result, graph_name=graph_name)
        result = self._fallback.persist_graph_document(
            graph_id=graph_id,
            graph_name=graph_name,
            graph_document=graph_document,
            ontology=ontology,
        )
        if isinstance(result, GraphBuildProductResult):
            return result
        if isinstance(result, dict):
            return self._to_product_result(result, graph_name=graph_name)
        return self._to_product_result(
            {
                "graph_id": result.graph_id,
                "graph_name": result.graph_name,
                "node_count": result.node_count,
                "edge_count": result.edge_count,
                "chunks_processed": result.chunks_processed,
                "warnings": getattr(result, "warnings", []),
            },
            graph_name=graph_name,
        )

    def backend_status(self) -> dict[str, object]:
        return self._runtime_settings.dependency_status()

    def _to_product_result(self, result: dict, *, graph_name: str) -> GraphBuildProductResult:
        return GraphBuildProductResult(
            graph_id=str(result["graph_id"]),
            graph_name=str(result.get("graph_name", graph_name)),
            node_count=int(result.get("node_count", 0)),
            edge_count=int(result.get("edge_count", 0)),
            chunks_processed=int(result.get("chunks_processed", 0)),
            warnings=list(result.get("warnings", [])),
        )
