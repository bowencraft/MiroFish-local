import json
import sys
import types
import importlib

from flask import Flask

simulation_manager_stub = types.ModuleType("app.services.simulation_manager")


class _SimulationManager:
    def list_simulations(self, project_id):
        return []


simulation_manager_stub.SimulationManager = _SimulationManager
sys.modules.setdefault("app.services.simulation_manager", simulation_manager_stub)
sys.modules.pop("app.api.simulation", None)
simulation_api = importlib.import_module("app.api.simulation")
simulation_bp = simulation_api.simulation_bp


def test_simulation_config_realtime_route_reads_config_file(monkeypatch, tmp_path):
    app = Flask(__name__)
    app.register_blueprint(simulation_bp, url_prefix="/api/simulation")
    client = app.test_client()

    sim_dir = tmp_path / "sim_123"
    sim_dir.mkdir()
    (sim_dir / "simulation_config.json").write_text(
        json.dumps(
            {
                "agent_configs": [{"name": "梅达多"}],
                "time_config": {"total_simulation_hours": 24},
                "event_config": {"initial_posts": [], "hot_topics": []},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (sim_dir / "state.json").write_text(
        json.dumps({"status": "preparing", "profiles_generated": True, "config_generated": True}, ensure_ascii=False),
        encoding="utf-8",
    )

    monkeypatch.setattr(simulation_api.Config, "OASIS_SIMULATION_DATA_DIR", str(tmp_path))

    response = client.get("/api/simulation/sim_123/config/realtime")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["simulation_id"] == "sim_123"
    assert payload["data"]["summary"]["total_agents"] == 1
    assert payload["data"]["generation_stage"] == "generating_config"
