from __future__ import annotations

from typing import Any


class SimulationMemoryOrchestrator:
    def __init__(self, memory_runtime):
        self._memory_runtime = memory_runtime

    def persist_batch(
        self,
        *,
        graph_id: str,
        batch_index: int,
        activities: list[dict[str, Any]],
        statistics: dict[str, Any],
    ) -> dict[str, Any]:
        payload = {
            "checkpoint": f"simulation_batch_{batch_index}",
            "metadata": {
                "source": "simulation_writeback",
                "graph_id": graph_id,
                "batch_size": len(activities),
                "orchestrator": "simulation_memory",
            },
            "activities": activities,
            "statistics": statistics,
        }
        state = self._memory_runtime.save(graph_id, payload)
        return {
            "checkpoint_id": getattr(state, "checkpoint_id", None),
            "backend": getattr(getattr(self._memory_runtime, "_memory_store", None), "backend", "scaffold"),
            "batch_size": len(activities),
        }
