"""Build local graph documents from raw text and ontology definitions."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Iterable

from ..graph_store.types import GraphDocument, GraphEntity, GraphRelation
from .chinese_ie.fallbacks import HeuristicChineseGraphFallback
from .graph_enrichment_service import GraphEnrichmentService
from .graph_product.models import GraphBuildRequest
from ..utils.logger import get_logger


logger = get_logger("mirofish.graph_ingestion_service")


@dataclass(slots=True)
class GraphBuildResult:
    graph_id: str
    graph_name: str
    documents: list[GraphDocument]
    nodes: list[GraphEntity]
    edges: list[GraphRelation]
    chunks_processed: int

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)


class GraphIngestionService:
    """Convert text chunks into graph documents and store them locally."""

    def __init__(self, graph_store, enrichment_service=None):
        self.graph_store = graph_store
        self.enrichment_service = enrichment_service or GraphEnrichmentService()

    def build_graph(
        self,
        *,
        graph_id: str,
        graph_name: str,
        text: str,
        ontology: dict[str, Any],
        chunk_size: int,
        chunk_overlap: int,
    ) -> GraphBuildResult:
        request = GraphBuildRequest(
            graph_id=graph_id,
            graph_name=graph_name,
            text=text,
            ontology=ontology,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        graph_document = HeuristicChineseGraphFallback().build_graph_document(request)
        return self.persist_graph_document(
            graph_id=graph_id,
            graph_name=graph_name,
            graph_document=graph_document,
            ontology=ontology,
        )

    def build_graph_from_chunks(
        self,
        *,
        graph_id: str,
        graph_name: str,
        chunks: Iterable[str],
        ontology: dict[str, Any],
    ) -> GraphBuildResult:
        documents = self._build_documents(graph_id=graph_id, chunks=list(chunks), ontology=ontology)
        return self.persist_graph_document(
            graph_id=graph_id,
            graph_name=graph_name,
            graph_document={"documents": documents},
            ontology=ontology,
        )

    def persist_graph_document(
        self,
        *,
        graph_id: str,
        graph_name: str,
        graph_document: dict[str, Any],
        ontology: dict[str, Any],
    ) -> GraphBuildResult:
        del ontology
        documents = list(graph_document.get("documents", []))
        if not documents:
            documents = [self._legacy_document_from_nodes_and_edges(graph_id=graph_id, graph_document=graph_document)]
        documents = self._enrich_documents(graph_id, documents)
        self.graph_store.replace_graph(graph_id=graph_id, documents=documents)
        snapshot = self.graph_store.get_graph_snapshot(graph_id)
        return GraphBuildResult(
            graph_id=graph_id,
            graph_name=graph_name,
            documents=documents,
            nodes=list(snapshot.nodes),
            edges=list(snapshot.edges),
            chunks_processed=len(documents),
        )

    def _enrich_documents(self, graph_id: str, documents: list[GraphDocument]) -> list[GraphDocument]:
        try:
            return self.enrichment_service.enrich_documents(graph_id, documents)
        except Exception as exc:
            logger.warning(
                "graph enrichment failed before persistence: graph_id=%s document_count=%s error=%s",
                graph_id,
                len(documents),
                exc,
            )
            return documents

    def _legacy_document_from_nodes_and_edges(
        self,
        *,
        graph_id: str,
        graph_document: dict[str, Any],
    ) -> GraphDocument:
        nodes = [
            GraphEntity(
                node_id=node["id"],
                name=node["name"],
                entity_type=node.get("entity_type", "entity"),
                aliases=list(node.get("aliases", [])),
            )
            for node in graph_document.get("nodes", [])
        ]
        edges = [
            GraphRelation(
                edge_id=edge.get("edge_id", self._stable_id("edge", f"{edge['source']}:{edge['target']}:{edge['relation_type']}")),
                source_node_id=edge["source"],
                target_node_id=edge["target"],
                relation_type=edge["relation_type"],
                fact=edge.get("fact", ""),
                evidence_text=edge.get("evidence_text", edge.get("fact", "")),
            )
            for edge in graph_document.get("edges", [])
        ]
        return GraphDocument(
            graph_id=graph_id,
            chunk_id=f"{graph_id}_chunk_1",
            text=graph_document.get("text", ""),
            entities=nodes,
            relations=edges,
        )

    def _stable_id(self, prefix: str, raw_value: str) -> str:
        digest = hashlib.sha1(raw_value.encode("utf-8")).hexdigest()[:12]
        return f"{prefix}_{digest}"
