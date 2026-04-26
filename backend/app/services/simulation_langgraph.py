from __future__ import annotations

import time
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph


class SimulationGraphState(TypedDict, total=False):
    simulation_id: str
    run_state: dict[str, Any]
    positions: dict[str, int]
    process_running: bool
    checkpoint_report: dict[str, Any]
    error: str | None
    completed: bool


class SimulationGraphRunner:
    """Drive simulation monitoring through a LangGraph state graph."""

    def __init__(self, delegate, *, poll_interval_seconds: float = 0.0):
        self._delegate = delegate
        self._poll_interval_seconds = max(poll_interval_seconds, 0.0)
        self._graph = self._build_graph()

    def run(self, simulation_id: str) -> dict[str, Any]:
        initial_state: SimulationGraphState = {
            "simulation_id": simulation_id,
            "positions": {"twitter": 0, "reddit": 0},
            "process_running": True,
            "completed": False,
            "error": None,
        }
        return self._graph.invoke(initial_state)

    def _build_graph(self):
        graph = StateGraph(SimulationGraphState)
        graph.add_node("load_simulation_state", self._load_simulation_state)
        graph.add_node("dispatch_or_resume_platform_run", self._dispatch_or_resume_platform_run)
        graph.add_node("collect_platform_actions", self._collect_platform_actions)
        graph.add_node("persist_memory_batch", self._persist_memory_batch)
        graph.add_node("update_run_state", self._update_run_state)
        graph.add_node("finalize_simulation", self._finalize_simulation)
        graph.add_edge(START, "load_simulation_state")
        graph.add_edge("load_simulation_state", "dispatch_or_resume_platform_run")
        graph.add_edge("dispatch_or_resume_platform_run", "collect_platform_actions")
        graph.add_edge("collect_platform_actions", "persist_memory_batch")
        graph.add_edge("persist_memory_batch", "update_run_state")
        graph.add_conditional_edges(
            "update_run_state",
            self._decide_next_step,
            {
                "collect_platform_actions": "collect_platform_actions",
                "finalize_simulation": "finalize_simulation",
            },
        )
        graph.add_edge("finalize_simulation", END)
        return graph.compile()

    def _load_simulation_state(self, state: SimulationGraphState) -> SimulationGraphState:
        run_state = self._delegate.load_simulation_state(state["simulation_id"])
        return {"run_state": run_state}

    def _dispatch_or_resume_platform_run(self, state: SimulationGraphState) -> SimulationGraphState:
        result = self._delegate.dispatch_or_resume_platform_run(
            state["simulation_id"],
            state["run_state"],
        )
        return {"process_running": bool(result.get("process_running", True))}

    def _collect_platform_actions(self, state: SimulationGraphState) -> SimulationGraphState:
        result = self._delegate.collect_platform_actions(
            state["simulation_id"],
            state["run_state"],
            state.get("positions", {"twitter": 0, "reddit": 0}),
        )
        return {
            "run_state": result.get("state", state["run_state"]),
            "positions": result.get("positions", state.get("positions", {"twitter": 0, "reddit": 0})),
            "process_running": bool(result.get("process_running", False)),
        }

    def _persist_memory_batch(self, state: SimulationGraphState) -> SimulationGraphState:
        checkpoint_report = self._delegate.persist_memory_batch(state["simulation_id"])
        return {"checkpoint_report": checkpoint_report}

    def _update_run_state(self, state: SimulationGraphState) -> SimulationGraphState:
        self._delegate.update_run_state(state["simulation_id"], state["run_state"])
        if state.get("process_running", False) and self._poll_interval_seconds:
            time.sleep(self._poll_interval_seconds)
        return {}

    def _decide_next_step(self, state: SimulationGraphState) -> str:
        if state.get("process_running", False):
            return "collect_platform_actions"
        return "finalize_simulation"

    def _finalize_simulation(self, state: SimulationGraphState) -> SimulationGraphState:
        final_state = self._delegate.finalize_simulation(
            state["simulation_id"],
            state["run_state"],
            state.get("process_running", False),
            state.get("positions", {"twitter": 0, "reddit": 0}),
        )
        return {"run_state": final_state, "completed": True}
