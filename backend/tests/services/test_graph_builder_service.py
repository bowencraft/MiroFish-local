from app.graph_store.factory import create_graph_store
from app.models.project import Project, ProjectStatus
from app.models.task import TaskManager, TaskStatus
import app.services.graph_builder as graph_builder_module

from app.services.graph_builder import GraphBuilderService


class ImmediateThread:
    def __init__(self, target, args=(), daemon=None):
        self._target = target
        self._args = args
        self.daemon = daemon

    def start(self):
        self._target(*self._args)


def test_build_graph_async_persists_project_success(monkeypatch):
    service = GraphBuilderService(graph_store=create_graph_store())
    project = Project(
        project_id="proj_demo",
        name="Demo Project",
        status=ProjectStatus.ONTOLOGY_GENERATED,
        created_at="2026-04-21T00:00:00",
        updated_at="2026-04-21T00:00:00",
    )
    saved_states = []

    monkeypatch.setattr(graph_builder_module.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(graph_builder_module.ProjectManager, "get_project", lambda project_id: project)
    monkeypatch.setattr(
        graph_builder_module.ProjectManager,
        "save_project",
        lambda value: saved_states.append((value.status, value.graph_id, value.error, value.graph_build_task_id)),
    )

    task_id = service.build_graph_async(
        project_id="proj_demo",
        text="梅达多继承了家族头衔。",
        ontology={
            "entity_types": [{"name": "person", "attributes": []}, {"name": "title", "attributes": []}],
            "edge_types": [{"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"}],
        },
        graph_name="Demo Graph",
        chunk_size=100,
        chunk_overlap=0,
    )

    task = TaskManager().get_task(task_id)

    assert task is not None
    assert task.status == TaskStatus.COMPLETED
    assert task.result is not None
    assert task.result["graph_id"] == project.graph_id
    assert task.result["graph_info"]["graph_id"] == project.graph_id
    assert task.result["chunks_processed"] == 1
    assert project.status == ProjectStatus.GRAPH_COMPLETED
    assert project.graph_id is not None
    assert project.error is None
    assert project.graph_build_task_id == task_id
    assert saved_states[0] == (ProjectStatus.GRAPH_BUILDING, None, None, task_id)
    assert saved_states[1] == (ProjectStatus.GRAPH_BUILDING, project.graph_id, None, task_id)
    assert saved_states[-1][0] == ProjectStatus.GRAPH_COMPLETED


def test_build_graph_async_persists_project_failure(monkeypatch):
    service = GraphBuilderService(graph_store=create_graph_store())
    project = Project(
        project_id="proj_demo_fail",
        name="Demo Project",
        status=ProjectStatus.GRAPH_BUILDING,
        created_at="2026-04-21T00:00:00",
        updated_at="2026-04-21T00:00:00",
    )
    saved_states = []

    monkeypatch.setattr(graph_builder_module.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(graph_builder_module.ProjectManager, "get_project", lambda project_id: project)
    monkeypatch.setattr(
        graph_builder_module.ProjectManager,
        "save_project",
        lambda value: saved_states.append((value.status, value.graph_id, value.error, value.graph_build_task_id)),
    )

    def boom(_request):
        raise RuntimeError("build failed")

    monkeypatch.setattr(service.graph_build_product, "build", boom)

    task_id = service.build_graph_async(
        project_id="proj_demo_fail",
        text="梅达多继承了家族头衔。",
        ontology={"entity_types": [], "edge_types": []},
        graph_name="Demo Graph",
        chunk_size=100,
        chunk_overlap=0,
    )

    task = TaskManager().get_task(task_id)

    assert task is not None
    assert task.status == TaskStatus.FAILED
    assert project.status == ProjectStatus.FAILED
    assert project.error == "build failed"
    assert project.graph_build_task_id == task_id
    assert saved_states[0] == (ProjectStatus.GRAPH_BUILDING, None, None, task_id)
    assert saved_states[1] == (ProjectStatus.GRAPH_BUILDING, project.graph_id, None, task_id)
    assert saved_states[-1][0] == ProjectStatus.FAILED
