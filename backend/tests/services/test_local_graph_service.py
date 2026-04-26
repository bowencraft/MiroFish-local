import sys
import types

simulation_manager_stub = types.ModuleType("app.services.simulation_manager")


class _SimulationManager:
    def list_simulations(self, project_id):
        return []


class _SimulationState:
    pass


class _SimulationStatus:
    pass


simulation_manager_stub.SimulationManager = _SimulationManager
simulation_manager_stub.SimulationState = _SimulationState
simulation_manager_stub.SimulationStatus = _SimulationStatus
sys.modules.setdefault("app.services.simulation_manager", simulation_manager_stub)

from app.graph_store.factory import create_graph_store
from app.models.project import Project, ProjectStatus
from app.services.local_graph_service import ensure_local_project_graph


def test_ensure_local_project_graph_rebuilds_missing_snapshot(monkeypatch):
    store = create_graph_store()
    project = Project(
        project_id="proj_demo",
        name="Demo Project",
        status=ProjectStatus.ONTOLOGY_GENERATED,
        created_at="2026-04-21T00:00:00",
        updated_at="2026-04-21T00:00:00",
        ontology={
            "entity_types": [{"name": "person", "attributes": []}, {"name": "title", "attributes": []}],
            "edge_types": [{"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"}],
        },
    )
    saved_projects = []

    monkeypatch.setattr("app.services.local_graph_service._is_graph_stack_enabled", lambda: True)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_project", lambda project_id: project)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_extracted_text", lambda project_id: "梅达多继承了家族头衔。")
    monkeypatch.setattr(
        "app.services.local_graph_service.ProjectManager.save_project",
        lambda value: saved_projects.append((value.status, value.graph_id, value.error)),
    )
    monkeypatch.setattr("app.services.local_graph_service.create_graph_store", lambda: store)

    result = ensure_local_project_graph("proj_demo")

    assert result is not None
    assert result.rebuilt is True
    assert result.graph_data["node_count"] >= 2
    assert any(edge["relation_type"] == "INHERITS" for edge in result.graph_data["edges"])
    assert project.status == ProjectStatus.GRAPH_COMPLETED
    assert project.graph_id == result.graph_id
    assert project.error is None
    assert saved_projects[-1][0] == ProjectStatus.GRAPH_COMPLETED


def test_ensure_local_project_graph_rebuilds_failed_project_when_snapshot_missing(monkeypatch):
    store = create_graph_store()
    project = Project(
        project_id="proj_failed",
        name="Failed Project",
        status=ProjectStatus.FAILED,
        graph_id="mirofish_failed_graph",
        created_at="2026-04-21T00:00:00",
        updated_at="2026-04-21T00:00:00",
        ontology={
            "entity_types": [{"name": "person", "attributes": []}, {"name": "title", "attributes": []}],
            "edge_types": [{"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"}],
        },
    )
    saved_projects = []

    monkeypatch.setattr("app.services.local_graph_service._is_graph_stack_enabled", lambda: True)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_project", lambda project_id: project)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_extracted_text", lambda project_id: "梅达多继承了家族头衔。")
    monkeypatch.setattr(
        "app.services.local_graph_service.ProjectManager.save_project",
        lambda value: saved_projects.append((value.status, value.graph_id, value.error)),
    )
    monkeypatch.setattr("app.services.local_graph_service.create_graph_store", lambda: store)

    result = ensure_local_project_graph("proj_failed")

    assert result is not None
    assert result.rebuilt is True
    assert result.graph_id == "mirofish_failed_graph"
    assert result.graph_data["node_count"] >= 2
    assert project.status == ProjectStatus.GRAPH_COMPLETED
    assert project.error is None
    assert saved_projects[0] == (ProjectStatus.GRAPH_BUILDING, "mirofish_failed_graph", None)
    assert saved_projects[-1][0] == ProjectStatus.GRAPH_COMPLETED


def test_ensure_local_project_graph_rebuilds_stale_building_project_when_task_is_missing(monkeypatch):
    store = create_graph_store()
    project = Project(
        project_id="proj_stale",
        name="Stale Building Project",
        status=ProjectStatus.GRAPH_BUILDING,
        graph_id="mirofish_stale_graph",
        graph_build_task_id="missing-task",
        created_at="2026-04-21T00:00:00",
        updated_at="2026-04-21T00:00:00",
        ontology={
            "entity_types": [{"name": "person", "attributes": []}, {"name": "title", "attributes": []}],
            "edge_types": [{"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"}],
        },
    )

    monkeypatch.setattr("app.services.local_graph_service._is_graph_stack_enabled", lambda: True)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_project", lambda project_id: project)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_extracted_text", lambda project_id: "梅达多继承了家族头衔。")
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.save_project", lambda value: None)
    monkeypatch.setattr("app.services.local_graph_service.create_graph_store", lambda: store)

    result = ensure_local_project_graph("proj_stale")

    assert result is not None
    assert result.rebuilt is True
    assert result.graph_data["node_count"] >= 2
    assert project.status == ProjectStatus.GRAPH_COMPLETED


def test_ensure_local_project_graph_rebuild_uses_graph_build_product(monkeypatch):
    store = create_graph_store()
    project = Project(
        project_id="proj_product",
        name="Product Graph",
        status=ProjectStatus.ONTOLOGY_GENERATED,
        extraction_profile="fiction_literary",
        created_at="2026-04-24T00:00:00",
        updated_at="2026-04-24T00:00:00",
        ontology={
            "entity_types": [{"name": "Person", "attributes": []}, {"name": "Title", "attributes": []}],
            "edge_types": [{"name": "INHERITS", "source_entity_type": "Person", "target_entity_type": "Title"}],
        },
    )
    calls = {}

    class _FakeProduct:
        def build(self, request):
            calls["graph_id"] = request.graph_id
            calls["text"] = request.text
            calls["request_extraction_profile"] = request.extraction_profile
            store.replace_graph(
                request.graph_id,
                [
                    __import__("app.graph_store.types", fromlist=["GraphDocument"]).GraphDocument(
                        graph_id=request.graph_id,
                        chunk_id=f"{request.graph_id}_chunk_1",
                        text=request.text,
                        entities=[
                            __import__("app.graph_store.types", fromlist=["GraphEntity"]).GraphEntity(
                                node_id="person:梅达多",
                                name="梅达多",
                                entity_type="person",
                            ),
                            __import__("app.graph_store.types", fromlist=["GraphEntity"]).GraphEntity(
                                node_id="title:泰拉尔巴头衔",
                                name="泰拉尔巴头衔",
                                entity_type="title",
                            ),
                        ],
                        relations=[
                            __import__("app.graph_store.types", fromlist=["GraphRelation"]).GraphRelation(
                                edge_id="edge_1",
                                source_node_id="person:梅达多",
                                target_node_id="title:泰拉尔巴头衔",
                                relation_type="INHERITS",
                                fact="梅达多继承了泰拉尔巴头衔",
                                evidence_text="梅达多继承了泰拉尔巴头衔",
                            )
                        ],
                    )
                ],
            )
            return {"graph_id": request.graph_id}

    monkeypatch.setattr("app.services.local_graph_service._is_graph_stack_enabled", lambda: True)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_project", lambda project_id: project)
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.get_extracted_text", lambda project_id: "梅达多继承了泰拉尔巴头衔。")
    monkeypatch.setattr("app.services.local_graph_service.ProjectManager.save_project", lambda value: None)
    monkeypatch.setattr("app.services.local_graph_service.create_graph_store", lambda: store)
    def _create_product(graph_store=None, explicit_profile=None, allow_llm=True, allow_paddle=True):
        calls["explicit_profile"] = explicit_profile
        calls["allow_llm"] = allow_llm
        calls["allow_paddle"] = allow_paddle
        return _FakeProduct()

    monkeypatch.setattr("app.services.local_graph_service.create_graph_build_product", _create_product)

    result = ensure_local_project_graph("proj_product")

    assert result is not None
    assert result.rebuilt is True
    assert calls["graph_id"].startswith("mirofish_")
    assert calls["explicit_profile"] == "fiction_literary"
    assert calls["request_extraction_profile"] == "fiction_literary"
    assert calls["allow_llm"] is False
    assert calls["allow_paddle"] is False
    assert result.graph_data["edge_count"] == 1
    assert result.graph_data["nodes"][0]["name"] == "梅达多"
