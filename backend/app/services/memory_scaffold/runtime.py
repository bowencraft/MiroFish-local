from __future__ import annotations

from .state_models import GraphMemoryState


class MemoryScaffoldRuntime:
    def save(self, graph_id: str, payload: dict | None = None) -> GraphMemoryState:
        del payload
        return GraphMemoryState(graph_id=graph_id, checkpoint_id=None, metadata={})

    def load(self, graph_id: str) -> GraphMemoryState:
        return GraphMemoryState(graph_id=graph_id, checkpoint_id=None, metadata={})
