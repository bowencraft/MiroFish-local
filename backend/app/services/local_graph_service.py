"""Helpers for keeping legacy project graphs available on the local graph store."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from ..config import Config
from ..models.project import Project, ProjectManager, ProjectStatus
from ..models.task import TaskManager, TaskStatus
from ..graph_store.factory import create_graph_store
from ..utils.logger import get_logger
from .graph_product.build_product import create_graph_build_product
from .graph_product.models import GraphBuildRequest
from .simulation_manager import SimulationManager

logger = get_logger("mirofish.local_graph_service")


@dataclass
class LocalGraphSyncResult:
    graph_id: str
    graph_data: dict
    rebuilt: bool = False


def _empty_graph_data(graph_id: str) -> dict:
    return {
        "graph_id": graph_id,
        "nodes": [],
        "edges": [],
        "node_count": 0,
        "edge_count": 0,
    }


def _snapshot_to_graph_data(snapshot) -> dict:
    graph_data = snapshot.to_dict()
    graph_data.setdefault("metadata", {})
    return graph_data


def _is_graph_stack_enabled() -> bool:
    enabled_flag = os.environ.get("GRAPH_STACK_ENABLED", "").strip().lower()
    if enabled_flag:
        return enabled_flag in {"1", "true", "yes", "on"}
    return Config.is_graph_stack_enabled()


def _find_project_by_graph_id(graph_id: str) -> Optional[Project]:
    for project in ProjectManager.list_projects(limit=1000):
        if project.graph_id == graph_id:
            return project
    return None


def _persist_graph_id_for_project(project: Project, graph_id: str) -> None:
    if project.graph_id != graph_id:
        project.graph_id = graph_id

    project.status = ProjectStatus.GRAPH_COMPLETED
    project.error = None
    ProjectManager.save_project(project)

    manager = SimulationManager()
    for simulation in manager.list_simulations(project_id=project.project_id):
        if simulation.graph_id != graph_id:
            simulation.graph_id = graph_id
            manager._save_simulation_state(simulation)


def _is_project_build_task_active(project: Project) -> bool:
    task_id = getattr(project, "graph_build_task_id", None)
    if not task_id:
        return False
    task = TaskManager().get_task(task_id)
    if task is None:
        return False
    return task.status in {TaskStatus.PENDING, TaskStatus.PROCESSING}


def _load_local_project_graph(project: Project, target_graph_id: Optional[str] = None) -> LocalGraphSyncResult:
    graph_id = target_graph_id or project.graph_id or f"mirofish_{project.project_id.replace('proj_', '')}"
    logger.info("本地图谱读取已切换为 graph store 模式: project_id=%s graph_id=%s", project.project_id, graph_id)
    store = create_graph_store()
    graph_data = _snapshot_to_graph_data(store.get_graph_snapshot(graph_id))
    if graph_data.get("node_count", 0) > 0 or graph_data.get("edge_count", 0) > 0:
        _persist_graph_id_for_project(project, graph_id)
    return LocalGraphSyncResult(graph_id=graph_id, graph_data=graph_data, rebuilt=False)


def _rebuild_local_project_graph(project: Project, target_graph_id: Optional[str] = None) -> LocalGraphSyncResult:
    graph_id = target_graph_id or project.graph_id or f"mirofish_{project.project_id.replace('proj_', '')}"
    text = ProjectManager.get_extracted_text(project.project_id)
    if not text:
        raise ValueError(f"项目 {project.project_id} 缺少提取文本，无法重建本地图谱")

    ontology = project.ontology
    if not ontology:
        raise ValueError(f"项目 {project.project_id} 缺少 ontology，无法重建本地图谱")

    logger.info("开始重建本地图谱: project_id=%s graph_id=%s", project.project_id, graph_id)
    project.status = ProjectStatus.GRAPH_BUILDING
    project.graph_id = graph_id
    project.error = None
    ProjectManager.save_project(project)

    try:
        store = create_graph_store()
        product = create_graph_build_product(
            graph_store=store,
            explicit_profile=project.extraction_profile,
            allow_llm=False,
            allow_paddle=False,
        )
        product.build(
            GraphBuildRequest(
                graph_id=graph_id,
                graph_name=project.name or "MiroFish Graph",
                text=text,
                ontology=ontology,
                chunk_size=Config.resolve_graph_chunk_size(project.chunk_size),
                chunk_overlap=Config.resolve_graph_chunk_overlap(project.chunk_overlap),
                extraction_profile=project.extraction_profile,
            )
        )
        snapshot = store.get_graph_snapshot(graph_id)
        graph_data = _snapshot_to_graph_data(snapshot)
        _persist_graph_id_for_project(project, graph_id)
        return LocalGraphSyncResult(graph_id=graph_id, graph_data=graph_data, rebuilt=True)
    except Exception as exc:
        project.status = ProjectStatus.FAILED
        project.error = str(exc)
        ProjectManager.save_project(project)
        raise


def ensure_local_project_graph(project_id: str, preferred_graph_id: Optional[str] = None) -> Optional[LocalGraphSyncResult]:
    """Ensure a project's graph exists on the local graph stack when the stack is enabled."""
    if not _is_graph_stack_enabled():
        return None

    project = ProjectManager.get_project(project_id)
    if not project:
        raise ValueError(f"项目不存在: {project_id}")

    graph_id = preferred_graph_id or project.graph_id
    graph_id = graph_id or f"mirofish_{project.project_id.replace('proj_', '')}"
    store = create_graph_store()
    snapshot = store.get_graph_snapshot(graph_id)
    graph_data = _snapshot_to_graph_data(snapshot)
    if graph_data.get("node_count", 0) > 0 or graph_data.get("edge_count", 0) > 0:
        if project.graph_id != graph_id:
            _persist_graph_id_for_project(project, graph_id)
        return LocalGraphSyncResult(graph_id=graph_id, graph_data=graph_data, rebuilt=False)
    if project.status == ProjectStatus.GRAPH_BUILDING and _is_project_build_task_active(project):
        logger.info(
            "项目仍在构建且本地尚无图数据: project_id=%s graph_id=%s",
            project.project_id,
            graph_id,
        )
        return LocalGraphSyncResult(
            graph_id=graph_id,
            graph_data=_empty_graph_data(graph_id),
            rebuilt=False,
        )

    loaded = _load_local_project_graph(project, target_graph_id=graph_id)
    if loaded.graph_data.get("node_count", 0) > 0 or loaded.graph_data.get("edge_count", 0) > 0:
        return loaded
    return _rebuild_local_project_graph(project, target_graph_id=graph_id)


def ensure_local_graph_by_graph_id(graph_id: str) -> Optional[LocalGraphSyncResult]:
    """Ensure a graph remains available locally using a graph_id lookup."""
    if not _is_graph_stack_enabled():
        return None

    project = _find_project_by_graph_id(graph_id)
    if not project:
        return None

    return ensure_local_project_graph(project.project_id, preferred_graph_id=graph_id)
