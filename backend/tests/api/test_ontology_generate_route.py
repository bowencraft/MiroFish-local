import io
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

graph_api = importlib.import_module("app.api.graph")
graph_bp = graph_api.graph_bp


def test_generate_ontology_route_returns_project_payload_when_generator_falls_back(monkeypatch):
    app = Flask(__name__)
    app.register_blueprint(graph_bp, url_prefix="/api/graph")
    client = app.test_client()

    class _Project:
        def __init__(self):
            self.project_id = "proj_demo"
            self.name = "Demo"
            self.files = []
            self.ontology = None
            self.analysis_summary = ""
            self.status = "created"
            self.simulation_requirement = ""
            self.extraction_profile = None
            self.total_text_length = 0

    saved = {}
    project = _Project()

    monkeypatch.setattr(graph_api.ProjectManager, "create_project", lambda name: project)
    monkeypatch.setattr(
        graph_api.ProjectManager,
        "save_file_to_project",
        lambda project_id, file, filename: {"original_filename": filename, "size": 8, "path": "/tmp/demo.txt"},
    )
    monkeypatch.setattr(graph_api.ProjectManager, "save_extracted_text", lambda project_id, text: None)
    monkeypatch.setattr(
        graph_api.ProjectManager,
        "save_project",
        lambda current: saved.update(
            {
                "project_id": current.project_id,
                "ontology": current.ontology,
                "extraction_profile": current.extraction_profile,
            }
        ),
    )
    monkeypatch.setattr(graph_api.FileParser, "extract_text", lambda path: "梅达多继承了家族头衔。阿达尔达反对。")
    monkeypatch.setattr(graph_api.TextProcessor, "preprocess_text", lambda text: text)

    class _Generator:
        def generate(self, document_texts, simulation_requirement, additional_context=None, content_profile=None):
            saved["generator_profile"] = content_profile
            return {
                "entity_types": [{"name": "Person", "attributes": []} for _ in range(10)],
                "edge_types": [{"name": "REPORTS_ON", "source_targets": [], "attributes": []}],
                "analysis_summary": "fallback ontology",
            }

    monkeypatch.setattr(graph_api, "OntologyGenerator", _Generator)

    response = client.post(
        "/api/graph/ontology/generate",
        data={
            "simulation_requirement": "测试项目创建",
            "project_name": "Demo",
            "content_profile": "fiction_literary",
            "files": (io.BytesIO(b"demo"), "demo.txt"),
        },
        content_type="multipart/form-data",
    )

    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["project_id"] == "proj_demo"
    assert payload["data"]["analysis_summary"] == "fallback ontology"
    assert payload["data"]["extraction_profile"] == "fiction_literary"
    assert saved["generator_profile"] == "fiction_literary"
    assert saved["extraction_profile"] == "fiction_literary"
    assert saved["project_id"] == "proj_demo"
