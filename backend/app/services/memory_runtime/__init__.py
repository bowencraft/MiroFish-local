from __future__ import annotations

from ...config import Config, GraphStackSettings
from ..memory_scaffold.runtime import MemoryScaffoldRuntime
from .langgraph_runner import LangGraphMemoryRuntime
from .langmem_store import LANGMEM_AVAILABLE, LangMemStore
from .simulation_orchestrator import SimulationMemoryOrchestrator


def build_memory_runtime(settings: GraphStackSettings | None = None):
    resolved_settings = settings or Config.get_graph_stack_settings()
    if not resolved_settings.memory_scaffold_enabled:
        return MemoryScaffoldRuntime()
    return LangGraphMemoryRuntime(
        memory_store=LangMemStore(
            backend=resolved_settings.memory_runtime_backend,
            llm_model=resolved_settings.llm_model_name,
        )
    )


__all__ = [
    "LANGMEM_AVAILABLE",
    "LangGraphMemoryRuntime",
    "LangMemStore",
    "SimulationMemoryOrchestrator",
    "build_memory_runtime",
]
