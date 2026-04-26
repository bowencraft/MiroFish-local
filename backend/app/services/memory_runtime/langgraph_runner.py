from __future__ import annotations

from typing import Any

from langgraph.checkpoint.base import empty_checkpoint
from langgraph.checkpoint.memory import InMemorySaver

from ..memory_scaffold.state_models import GraphMemoryState
from .langmem_store import LangMemStore


class LangGraphMemoryRuntime:
    """Persist lightweight graph-memory checkpoints through LangGraph primitives."""

    def __init__(
        self,
        *,
        checkpointer: InMemorySaver | None = None,
        memory_store: LangMemStore | None = None,
    ):
        self._checkpointer = checkpointer or InMemorySaver()
        self._memory_store = memory_store or LangMemStore()

    def save(self, graph_id: str, payload: dict[str, Any]) -> GraphMemoryState:
        checkpoint_id = self._memory_store.write_checkpoint(graph_id, payload)
        checkpoint = empty_checkpoint()
        checkpoint["id"] = checkpoint_id
        checkpoint["channel_values"] = {"payload": dict(payload)}
        checkpoint["channel_versions"] = {"payload": 1}
        checkpoint["updated_channels"] = ["payload"]
        self._checkpointer.put(
            self._checkpoint_config(graph_id),
            checkpoint,
            {
                "source": "update",
                "step": 0,
            },
            {"payload": 1},
        )
        latest = self._memory_store.read_latest(graph_id) or {}
        return GraphMemoryState(
            graph_id=graph_id,
            checkpoint_id=checkpoint_id,
            metadata=latest.get("metadata", {}),
        )

    def load(self, graph_id: str) -> GraphMemoryState:
        latest = self._memory_store.read_latest(graph_id)
        if latest is None:
            return GraphMemoryState(graph_id=graph_id, checkpoint_id=None, metadata={})
        return GraphMemoryState(
            graph_id=graph_id,
            checkpoint_id=latest.get("checkpoint_id"),
            metadata=dict(latest.get("metadata") or {}),
        )

    def get_payload(self, graph_id: str) -> dict[str, Any] | None:
        latest = self._memory_store.read_latest(graph_id)
        if latest is None:
            return None
        payload = latest.get("payload")
        return dict(payload) if isinstance(payload, dict) else None

    def search(self, graph_id: str, *, query: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        return self._memory_store.search(graph_id, query=query, limit=limit)

    def _checkpoint_config(self, graph_id: str) -> dict[str, dict[str, str]]:
        return {
            "configurable": {
                "thread_id": graph_id,
                "checkpoint_ns": "graph_memory",
            }
        }
