from __future__ import annotations

from .runtime import GraphitiRuntimeSettings


class GraphitiSearchAdapter:
    """Read adapter that defers to the local query service until isolated Graphiti is provisioned."""

    def __init__(self, runtime_settings: GraphitiRuntimeSettings, fallback_query_service):
        self._runtime_settings = runtime_settings
        self._fallback = fallback_query_service

    def get_graph_statistics(self, graph_id: str) -> dict:
        if self._runtime_settings.can_execute():
            return self._runtime_settings.execute(
                {
                    "action": "get_graph_statistics",
                    "graph_id": graph_id,
                    "runtime": {
                        "uri": self._runtime_settings.uri,
                        "database": self._runtime_settings.database,
                        "llm_model": self._runtime_settings.llm_model,
                        "state_file": self._runtime_settings.state_file,
                    },
                }
            )
        return self._fallback.get_graph_statistics(graph_id)

    def search_graph(self, graph_id: str, query: str, limit: int = 10, scope: str = "edges") -> dict:
        if self._runtime_settings.can_execute():
            return self._runtime_settings.execute(
                {
                    "action": "search_graph",
                    "graph_id": graph_id,
                    "query": query,
                    "limit": limit,
                    "scope": scope,
                    "runtime": {
                        "uri": self._runtime_settings.uri,
                        "database": self._runtime_settings.database,
                        "llm_model": self._runtime_settings.llm_model,
                        "state_file": self._runtime_settings.state_file,
                    },
                }
            )
        return self._fallback.search_graph(graph_id=graph_id, query=query, limit=limit, scope=scope)

    def backend_status(self) -> dict[str, object]:
        return self._runtime_settings.dependency_status()
