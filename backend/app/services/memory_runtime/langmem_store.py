from __future__ import annotations

from importlib.util import find_spec
from typing import Any

from langgraph.store.memory import InMemoryStore

LANGMEM_AVAILABLE = find_spec("langmem") is not None

if LANGMEM_AVAILABLE:
    from langmem import create_memory_store_manager
else:  # pragma: no cover - exercised through LANGMEM_AVAILABLE guards
    create_memory_store_manager = None


class LangMemStore:
    """Wrap LangGraph store primitives and optionally expose a LangMem manager."""

    def __init__(
        self,
        store: InMemoryStore | None = None,
        *,
        namespace_prefix: str = "graph_memory",
        backend: str = "langgraph",
        llm_model: str | None = None,
    ):
        self._store = store or InMemoryStore()
        self._namespace_prefix = namespace_prefix
        self._backend = self._resolve_backend(backend)
        self._llm_model = llm_model
        self._manager = None
        if self._backend == "langmem" and self._can_build_manager(llm_model):
            self._manager = create_memory_store_manager(
                llm_model,
                store=self._store,
                namespace=(self._namespace_prefix, "{langgraph_user_id}"),
            )

    @property
    def backend(self) -> str:
        return self._backend

    @property
    def manager(self):
        return self._manager

    def write_checkpoint(self, graph_id: str, payload: dict[str, Any]) -> str:
        checkpoint_id = str(payload.get("checkpoint") or payload.get("checkpoint_id") or "checkpoint_latest")
        record = {
            "checkpoint_id": checkpoint_id,
            "payload": dict(payload),
            "metadata": dict(payload.get("metadata") or {}),
            "backend": self._backend,
        }
        namespace = self._namespace(graph_id)
        self._store.put(namespace, checkpoint_id, record)
        self._store.put(namespace, "latest", record)
        return checkpoint_id

    def read_latest(self, graph_id: str) -> dict[str, Any] | None:
        item = self._store.get(self._namespace(graph_id), "latest")
        if item is None:
            return None
        return dict(item.value)

    def search(self, graph_id: str, *, query: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        items = self._store.search(self._namespace(graph_id), query=query, limit=limit)
        return [dict(item.value) for item in items]

    def _namespace(self, graph_id: str) -> tuple[str, ...]:
        return (self._namespace_prefix, graph_id)

    def _resolve_backend(self, backend: str) -> str:
        if backend == "langmem" and LANGMEM_AVAILABLE:
            return "langmem"
        return "langgraph"

    def _can_build_manager(self, llm_model: str | None) -> bool:
        if create_memory_store_manager is None or not llm_model:
            return False
        # LangMem delegates to LangChain model parsing, which needs an explicit provider
        # for custom names like "qwen3.5-plus". Keep checkpoint persistence available even
        # when the LLM-backed memory manager is not yet configured.
        return ":" in llm_model
