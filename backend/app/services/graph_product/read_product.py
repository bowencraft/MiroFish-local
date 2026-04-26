from __future__ import annotations

from ...config import Config
from ..graphiti_runtime.search_adapter import GraphitiSearchAdapter
from ..graphiti_runtime.runtime import GraphitiRuntimeSettings
from ..memory_runtime import build_memory_runtime


class GraphReadProduct:
    """Thin read facade so routes and tools can avoid binding to query internals."""

    def __init__(self, query_service, memory_runtime=None):
        settings = Config.get_graph_stack_settings()
        self._query_service = query_service
        if settings.graph_runtime_backend in {"graphiti", "graphiti_sidecar"}:
            self._query_service = GraphitiSearchAdapter(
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
                fallback_query_service=query_service,
            )
        self._memory_runtime = memory_runtime or build_memory_runtime(Config.get_graph_stack_settings())

    def get_entity_summary(self, graph_id: str, entity_id: str):
        return self._query_service.get_entity_summary(graph_id, entity_id)

    def search_graph(self, graph_id: str, query: str, limit: int = 10):
        return self._query_service.search_graph(graph_id, query=query, limit=limit)

    def list_nodes(self, graph_id: str):
        return self._query_service.list_nodes(graph_id)

    def list_edges(self, graph_id: str, include_temporal: bool = True):
        return self._query_service.list_edges(graph_id, include_temporal=include_temporal)

    def get_node(self, graph_id: str, node_uuid: str):
        return self._query_service.get_node(graph_id, node_uuid)

    def get_node_edges(self, graph_id: str, node_uuid: str):
        return self._query_service.get_node_edges(graph_id, node_uuid)

    def get_entities_by_type(self, graph_id: str, entity_type: str):
        return self._query_service.get_entities_by_type(graph_id, entity_type)

    def get_graph_statistics(self, graph_id: str):
        return self._query_service.get_graph_statistics(graph_id)

    def get_simulation_context(self, graph_id: str, simulation_requirement: str, limit: int = 30):
        return self._query_service.get_simulation_context(
            graph_id=graph_id,
            simulation_requirement=simulation_requirement,
            limit=limit,
        )

    def get_memory_state(self, graph_id: str):
        return self._memory_runtime.load(graph_id)
