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
sys.modules.setdefault("app.api.simulation", types.ModuleType("app.api.simulation"))
sys.modules.setdefault("app.api.report", types.ModuleType("app.api.report"))

from app.models.project import Project, ProjectStatus

graph_api = importlib.import_module("app.api.graph")
graph_bp = graph_api.graph_bp


def test_build_route_delegates_to_async_builder_without_zep_api_key(monkeypatch):
    app = Flask(__name__)
    app.register_blueprint(graph_bp, url_prefix="/api/graph")
    client = app.test_client()

    project = Project(
        project_id="proj_demo",
        name="Demo Project",
        status=ProjectStatus.ONTOLOGY_GENERATED,
        created_at="2026-04-21T00:00:00",
        updated_at="2026-04-21T00:00:00",
        ontology={
            "entity_types": [{"name": "person", "attributes": []}],
            "edge_types": [],
        },
    )
    saved_projects = []
    builder_call = {}

    monkeypatch.setattr(graph_api.ProjectManager, "get_project", lambda project_id: project)
    monkeypatch.setattr(graph_api.ProjectManager, "get_extracted_text", lambda project_id: "梅达多继承了家族头衔。")

    def fake_build_graph_async(
        self,
        text,
        ontology,
        graph_name,
        chunk_size,
        chunk_overlap,
        batch_size=3,
        project_id=None,
        extraction_profile=None,
    ):
        builder_call.update(
            {
                "project_id": project_id,
                "extraction_profile": extraction_profile,
                "text": text,
                "ontology": ontology,
                "graph_name": graph_name,
                "chunk_size": chunk_size,
                "chunk_overlap": chunk_overlap,
                "batch_size": batch_size,
            }
        )
        return "task_from_builder"

    monkeypatch.setattr(graph_api.GraphBuilderService, "build_graph_async", fake_build_graph_async)

    response = client.post(
        "/api/graph/build",
        json={
            "project_id": "proj_demo",
            "graph_name": "Demo Graph",
            "chunk_size": 256,
            "chunk_overlap": 8,
        },
    )

    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["task_id"] == "task_from_builder"
    assert payload["data"]["project_id"] == "proj_demo"
    assert builder_call == {
        "project_id": "proj_demo",
        "extraction_profile": None,
        "text": "梅达多继承了家族头衔。",
        "ontology": project.ontology,
        "graph_name": "Demo Graph",
        "chunk_size": 256,
        "chunk_overlap": 8,
        "batch_size": 3,
    }
    assert saved_projects == []
