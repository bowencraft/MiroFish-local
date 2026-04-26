from __future__ import annotations

from app.services.simulation_langgraph import SimulationGraphRunner


class _FakeDelegate:
    def __init__(self):
        self.calls: list[str] = []
        self.save_count = 0
        self.persist_count = 0
        self.positions = []

    def load_simulation_state(self, simulation_id: str):
        self.calls.append(f"load:{simulation_id}")
        return {"simulation_id": simulation_id, "runner_status": "running"}

    def dispatch_or_resume_platform_run(self, simulation_id: str, state: dict):
        self.calls.append(f"dispatch:{simulation_id}:{state['runner_status']}")
        return {"process_running": True}

    def collect_platform_actions(self, simulation_id: str, state: dict, positions: dict):
        self.calls.append(f"collect:{simulation_id}")
        self.positions.append(dict(positions))
        return {
            "state": {**state, "current_round": len(self.positions)},
            "positions": {"twitter": len(self.positions), "reddit": len(self.positions)},
            "process_running": len(self.positions) < 2,
        }

    def persist_memory_batch(self, simulation_id: str):
        self.calls.append(f"persist:{simulation_id}")
        self.persist_count += 1
        return {"checkpoint_writes": self.persist_count}

    def update_run_state(self, simulation_id: str, state: dict):
        self.calls.append(f"save:{simulation_id}:{state.get('current_round', 0)}")
        self.save_count += 1

    def finalize_simulation(self, simulation_id: str, state: dict, process_running: bool, positions: dict):
        self.calls.append(f"finalize:{simulation_id}:{process_running}")
        return {**state, "runner_status": "completed", "completed": True}


def test_simulation_graph_runner_loops_until_process_finishes():
    delegate = _FakeDelegate()
    runner = SimulationGraphRunner(delegate=delegate)

    result = runner.run("sim-demo")

    assert result["completed"] is True
    assert delegate.persist_count == 2
    assert delegate.save_count >= 2
    assert delegate.positions[0] == {"twitter": 0, "reddit": 0}
    assert delegate.calls[0] == "load:sim-demo"
    assert delegate.calls[-1] == "finalize:sim-demo:False"
