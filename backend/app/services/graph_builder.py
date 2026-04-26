"""Local graph builder service backed by the process-local graph store."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from ..graph_store.factory import create_graph_store
from ..graph_store.types import GraphSnapshot
from ..models.project import ProjectManager, ProjectStatus
from ..models.task import TaskManager, TaskStatus
from ..utils.locale import get_locale, set_locale, t
from .graph_ingestion_service import GraphBuildResult, GraphIngestionService
from .graph_product.build_product import GraphBuildProduct, create_graph_build_product
from .graph_product.models import GraphBuildRequest


@dataclass(slots=True)
class GraphInfo:
    graph_id: str
    node_count: int
    edge_count: int
    entity_types: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "graph_id": self.graph_id,
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "entity_types": self.entity_types,
        }


@dataclass(slots=True)
class PendingGraphBuild:
    graph_name: str
    ontology: dict[str, Any] | None = None
    chunks: list[str] = field(default_factory=list)
    episode_uuids: list[str] = field(default_factory=list)
    result: GraphBuildResult | None = None


class GraphBuilderService:
    """Build graphs through explicit local ingestion on the local graph stack."""

    _pending_graphs: dict[str, PendingGraphBuild] = {}
    _episode_to_graph: dict[str, str] = {}

    def __init__(self, api_key: Optional[str] = None, graph_store=None):
        self.api_key = api_key
        self.graph_store = graph_store or create_graph_store()
        self.ingestion_service = GraphIngestionService(graph_store=self.graph_store)
        self.graph_build_product = create_graph_build_product(graph_store=self.graph_store)
        self.task_manager = TaskManager()

    def build_graph_async(
        self,
        text: str,
        ontology: dict[str, Any],
        graph_name: str = "MiroFish Graph",
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        batch_size: int = 3,
        project_id: str | None = None,
        extraction_profile: str | None = None,
    ) -> str:
        task_id = self.task_manager.create_task(
            task_type="graph_build",
            metadata={
                "project_id": project_id,
                "graph_name": graph_name,
                "chunk_size": chunk_size,
                "text_length": len(text),
                "batch_size": batch_size,
                "extraction_profile": extraction_profile,
            },
        )
        self._persist_project_state(
            project_id=project_id,
            status=ProjectStatus.GRAPH_BUILDING,
            graph_id=None,
            error=None,
            graph_build_task_id=task_id,
        )
        current_locale = get_locale()
        thread = threading.Thread(
            target=self._build_graph_worker,
            args=(task_id, text, ontology, graph_name, chunk_size, chunk_overlap, current_locale, project_id, extraction_profile),
            daemon=True,
        )
        thread.start()
        return task_id

    def _build_graph_worker(
        self,
        task_id: str,
        text: str,
        ontology: dict[str, Any],
        graph_name: str,
        chunk_size: int,
        chunk_overlap: int,
        locale: str = "zh",
        project_id: str | None = None,
        extraction_profile: str | None = None,
    ) -> None:
        set_locale(locale)
        graph_id: str | None = None
        try:
            self.task_manager.update_task(
                task_id,
                status=TaskStatus.PROCESSING,
                progress=5,
                message=t("progress.startBuildingGraph"),
            )
            graph_id = self.create_graph(graph_name)
            self._persist_project_state(
                project_id=project_id,
                status=ProjectStatus.GRAPH_BUILDING,
                graph_id=graph_id,
                error=None,
                graph_build_task_id=task_id,
            )
            self.task_manager.update_task(
                task_id,
                progress=20,
                message=t("progress.ontologySet"),
            )
            request = GraphBuildRequest(
                graph_id=graph_id,
                graph_name=graph_name,
                text=text,
                ontology=ontology,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                extraction_profile=extraction_profile,
            )
            graph_build_product = (
                create_graph_build_product(graph_store=self.graph_store, explicit_profile=extraction_profile)
                if extraction_profile
                else self.graph_build_product
            )
            result = graph_build_product.build(request)
            self._pending_graphs[graph_id].result = result
            graph_info = self._get_graph_info(graph_id)
            self.task_manager.complete_task(
                task_id,
                {
                    "graph_id": graph_id,
                    "graph_info": graph_info.to_dict(),
                    "chunks_processed": result.chunks_processed,
                },
            )
            self._persist_project_state(
                project_id=project_id,
                status=ProjectStatus.GRAPH_COMPLETED,
                graph_id=graph_id,
                error=None,
                graph_build_task_id=task_id,
            )
        except Exception as exc:
            self._persist_project_state(
                project_id=project_id,
                status=ProjectStatus.FAILED,
                graph_id=graph_id,
                error=str(exc),
                graph_build_task_id=task_id,
            )
            self.task_manager.fail_task(task_id, str(exc))

    def create_graph(self, name: str, graph_id: Optional[str] = None) -> str:
        graph_id = graph_id or f"mirofish_{uuid.uuid4().hex[:16]}"
        self._pending_graphs[graph_id] = PendingGraphBuild(graph_name=name)
        self.graph_store.replace_graph(graph_id=graph_id, documents=[])
        return graph_id

    def set_ontology(self, graph_id: str, ontology: dict[str, Any]) -> None:
        pending = self._require_pending_graph(graph_id)
        pending.ontology = ontology

    def add_text_batches(
        self,
        graph_id: str,
        chunks: list[str],
        batch_size: int = 3,
        progress_callback: Optional[Callable] = None,
    ) -> list[str]:
        pending = self._require_pending_graph(graph_id)
        total_chunks = len(chunks)
        if total_chunks == 0:
            pending.chunks = []
            pending.episode_uuids = []
            return []

        pending.chunks = list(chunks)
        episode_uuids: list[str] = []
        for start in range(0, total_chunks, max(1, batch_size)):
            batch = chunks[start:start + max(1, batch_size)]
            for offset, _chunk in enumerate(batch):
                episode_uuid = f"{graph_id}_chunk_{start + offset + 1}"
                episode_uuids.append(episode_uuid)
                self._episode_to_graph[episode_uuid] = graph_id
            if progress_callback:
                progress_callback(
                    t(
                        "progress.sendingBatch",
                        current=(start // max(1, batch_size)) + 1,
                        total=(total_chunks + max(1, batch_size) - 1) // max(1, batch_size),
                        chunks=len(batch),
                    ),
                    (start + len(batch)) / total_chunks,
                )

        pending.episode_uuids = episode_uuids
        return episode_uuids

    def _wait_for_episodes(
        self,
        episode_uuids: list[str],
        progress_callback: Optional[Callable] = None,
        timeout: int = 600,
    ) -> None:
        del timeout
        if not episode_uuids:
            if progress_callback:
                progress_callback(t("progress.noEpisodesWait"), 1.0)
            return

        graph_id = self._episode_to_graph.get(episode_uuids[0])
        if graph_id is None:
            return

        pending = self._require_pending_graph(graph_id)
        if pending.result is None:
            pending.result = self.ingestion_service.build_graph_from_chunks(
                graph_id=graph_id,
                graph_name=pending.graph_name,
                chunks=pending.chunks,
                ontology=pending.ontology or {},
            )
        if progress_callback:
            progress_callback(t("progress.processingComplete", completed=len(episode_uuids), total=len(episode_uuids)), 1.0)

    def _get_graph_info(self, graph_id: str) -> GraphInfo:
        snapshot = self.graph_store.get_graph_snapshot(graph_id)
        entity_types = sorted({node.entity_type for node in snapshot.nodes})
        return GraphInfo(
            graph_id=graph_id,
            node_count=snapshot.node_count,
            edge_count=snapshot.edge_count,
            entity_types=entity_types,
        )

    def get_graph_data(self, graph_id: str) -> dict[str, Any]:
        snapshot = self.graph_store.get_graph_snapshot(graph_id)
        return self._snapshot_to_graph_data(snapshot)

    def delete_graph(self, graph_id: str) -> None:
        self.graph_store.replace_graph(graph_id=graph_id, documents=[])
        self._pending_graphs.pop(graph_id, None)
        for episode_uuid, mapped_graph_id in list(self._episode_to_graph.items()):
            if mapped_graph_id == graph_id:
                self._episode_to_graph.pop(episode_uuid, None)

    def _require_pending_graph(self, graph_id: str) -> PendingGraphBuild:
        pending = self._pending_graphs.get(graph_id)
        if pending is None:
            pending = PendingGraphBuild(graph_name=graph_id)
            self._pending_graphs[graph_id] = pending
        return pending

    def _snapshot_to_graph_data(self, snapshot: GraphSnapshot) -> dict[str, Any]:
        return snapshot.to_dict()

    def _persist_project_state(
        self,
        *,
        project_id: str | None,
        status: ProjectStatus,
        graph_id: str | None,
        error: str | None,
        graph_build_task_id: str | None = None,
    ) -> None:
        if not project_id:
            return
        project = ProjectManager.get_project(project_id)
        if project is None:
            return
        if graph_id:
            project.graph_id = graph_id
        if graph_build_task_id is not None:
            project.graph_build_task_id = graph_build_task_id
        project.status = status
        project.error = error
        ProjectManager.save_project(project)
