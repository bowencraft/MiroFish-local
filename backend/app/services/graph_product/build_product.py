from __future__ import annotations

import os

from ...config import Config
from ...utils.llm_client import LLMClient
from ..chinese_ie.runtime import build_chinese_ie_pipeline
from ..graph_ingestion_service import GraphIngestionService
from ..graphiti_runtime.ingestion_adapter import GraphitiIngestionAdapter
from ..graphiti_runtime.runtime import GraphitiRuntimeSettings
from ...graph_store.factory import create_graph_store
from .models import GraphBuildRequest


class GraphBuildProduct:
    """Coordinate graph extraction and persistence behind a stable product API."""

    def __init__(self, extraction_pipeline, ingestion_service):
        self._pipeline = extraction_pipeline
        self._ingestion_service = ingestion_service

    def build(self, request: GraphBuildRequest):
        graph_document = self._pipeline.build_graph_document(request)
        return self._ingestion_service.persist_graph_document(
            graph_id=request.graph_id,
            graph_name=request.graph_name,
            graph_document=graph_document,
            ontology=request.ontology,
        )


def create_graph_build_product(
    graph_store=None,
    explicit_profile: str | None = None,
    *,
    allow_llm: bool = True,
    allow_paddle: bool = True,
) -> GraphBuildProduct:
    settings = Config.get_graph_stack_settings()
    llm_client = None
    llm_enabled = (
        settings.qwen_normalizer_enabled
        or settings.qwen_schema_judge_enabled
        or settings.qwen_relation_enhancement_enabled
        or settings.qwen_structured_extraction_enabled
    )
    allow_llm_in_tests = (os.environ.get("GRAPH_ALLOW_LLM_IN_TESTS", "0") or "0").lower() in {"1", "true", "yes", "on"}
    if allow_llm and llm_enabled and settings.llm_api_key and ("PYTEST_CURRENT_TEST" not in os.environ or allow_llm_in_tests):
        llm_client = LLMClient(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model_name,
        )
    resolved_graph_store = graph_store or create_graph_store()
    ingestion_service = GraphIngestionService(graph_store=resolved_graph_store)
    if settings.graph_runtime_backend in {"graphiti", "graphiti_sidecar"}:
        ingestion_service = GraphitiIngestionAdapter(
            runtime_settings=GraphitiRuntimeSettings(
                uri=settings.neo4j_uri,
                database=settings.neo4j_database,
                llm_model=settings.llm_model_name,
                execution_mode="sidecar" if settings.graph_runtime_backend == "graphiti_sidecar" else settings.graphiti_execution_mode,
                python_bin=settings.graphiti_python_bin,
                helper_script=settings.graphiti_helper_script,
                state_file=settings.graphiti_state_file,
                sidecar_url=settings.graphiti_sidecar_url,
                sidecar_timeout_seconds=settings.graphiti_sidecar_timeout_seconds,
                sidecar_healthcheck_enabled=settings.graphiti_sidecar_healthcheck_enabled,
            ),
            fallback_ingestion_service=ingestion_service,
        )
    return GraphBuildProduct(
        extraction_pipeline=build_chinese_ie_pipeline(
            settings=settings,
            llm_client=llm_client,
            explicit_profile=explicit_profile,
            paddle_enabled=allow_paddle,
        ),
        ingestion_service=ingestion_service,
    )
