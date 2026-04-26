from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime
from queue import Empty, Queue
from typing import Any, Optional

from ..config import Config
from ..graph_store.factory import create_graph_store
from ..graph_store.types import GraphDocument, GraphEntity, GraphRelation
from .memory_runtime import build_memory_runtime
from .memory_runtime.simulation_orchestrator import SimulationMemoryOrchestrator
from .graph_enrichment_service import GraphEnrichmentService
from ..utils.logger import get_logger
from ..utils.locale import get_locale, set_locale

logger = get_logger("mirofish.local_graph_memory_updater")


@dataclass
class AgentActivity:
    platform: str
    agent_id: int
    agent_name: str
    action_type: str
    action_args: dict[str, Any]
    round_num: int
    timestamp: str


class LocalGraphMemoryUpdater:
    """Accumulate simulation activities and persist them to the local graph store."""

    BATCH_SIZE = 5
    SEND_INTERVAL = 0.5

    def __init__(self, graph_id: str, graph_store=None, memory_runtime=None, simulation_orchestrator=None):
        self.graph_id = graph_id
        self.graph_store = graph_store or create_graph_store()
        self.memory_runtime = memory_runtime or build_memory_runtime(Config.get_graph_stack_settings())
        self.simulation_orchestrator = simulation_orchestrator or SimulationMemoryOrchestrator(self.memory_runtime)
        self._activity_queue: Queue[AgentActivity] = Queue()
        self._buffer: list[AgentActivity] = []
        self._buffer_lock = threading.Lock()
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        self._total_activities = 0
        self._total_sent = 0
        self._total_items_sent = 0
        self._failed_count = 0
        self._skipped_count = 0
        self._checkpoint_writes = 0

    def start(self):
        if self._running:
            return
        locale = get_locale()
        self._running = True
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            args=(locale,),
            daemon=True,
            name=f"LocalGraphMemoryUpdater-{self.graph_id[:8]}",
        )
        self._worker_thread.start()

    def stop(self):
        self._running = False
        self.flush()
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=5)

    def add_activity(self, activity: AgentActivity):
        if activity.action_type == "DO_NOTHING":
            self._skipped_count += 1
            return
        self._activity_queue.put(activity)
        self._total_activities += 1

    def add_activity_from_dict(self, data: dict[str, Any], platform: str):
        if "event_type" in data:
            return
        self.add_activity(
            AgentActivity(
                platform=platform,
                agent_id=data.get("agent_id", 0),
                agent_name=data.get("agent_name", ""),
                action_type=data.get("action_type", ""),
                action_args=data.get("action_args", {}),
                round_num=data.get("round", 0),
                timestamp=data.get("timestamp", datetime.now().isoformat()),
            )
        )

    def flush(self):
        while not self._activity_queue.empty():
            try:
                activity = self._activity_queue.get_nowait()
                with self._buffer_lock:
                    self._buffer.append(activity)
            except Empty:
                break
        with self._buffer_lock:
            if not self._buffer:
                return
            self._persist_activities(self._buffer)
            self._buffer = []

    def get_stats(self) -> dict[str, Any]:
        with self._buffer_lock:
            buffer_size = len(self._buffer)
        return {
            "graph_id": self.graph_id,
            "batch_size": self.BATCH_SIZE,
            "total_activities": self._total_activities,
            "batches_sent": self._total_sent,
            "items_sent": self._total_items_sent,
            "failed_count": self._failed_count,
            "skipped_count": self._skipped_count,
            "checkpoint_writes": self._checkpoint_writes,
            "queue_size": self._activity_queue.qsize(),
            "buffer_sizes": {"default": buffer_size},
            "running": self._running,
        }

    def _worker_loop(self, locale: str = "zh"):
        set_locale(locale)
        while self._running or not self._activity_queue.empty():
            try:
                activity = self._activity_queue.get(timeout=1)
                should_flush = False
                with self._buffer_lock:
                    self._buffer.append(activity)
                    should_flush = len(self._buffer) >= self.BATCH_SIZE
                if should_flush:
                    self.flush()
            except Empty:
                continue
            except Exception as exc:
                self._failed_count += 1
                logger.warning("local graph memory updater loop failed: %s", exc)

    def _persist_activities(self, activities: list[AgentActivity]):
        snapshot = self.graph_store.get_graph_snapshot(self.graph_id)
        carry_document = GraphDocument(
            graph_id=self.graph_id,
            chunk_id="carry_existing_snapshot",
            text="",
            entities=list(snapshot.nodes),
            relations=list(snapshot.edges),
        )
        documents = [carry_document]
        for index, activity in enumerate(activities):
            document = self._activity_to_document(activity, index)
            if document is not None:
                documents.append(document)
        self.graph_store.replace_graph(self.graph_id, self._enrich_documents(documents))
        self._total_sent += 1
        self._total_items_sent += len(activities)
        self._write_memory_checkpoint(len(activities))

    def _enrich_documents(self, documents: list[GraphDocument]) -> list[GraphDocument]:
        try:
            return GraphEnrichmentService().enrich_documents(self.graph_id, documents)
        except Exception as exc:
            logger.warning(
                "simulation graph enrichment failed: graph_id=%s document_count=%s error=%s",
                self.graph_id,
                len(documents),
                exc,
            )
            return documents

    def _write_memory_checkpoint(self, batch_size: int):
        activities = [self._activity_to_payload(activity) for activity in self._buffer[-batch_size:]]
        self.simulation_orchestrator.persist_batch(
            graph_id=self.graph_id,
            batch_index=self._total_sent,
            activities=activities,
            statistics={
                "total_activities": self._total_activities,
                "batches_sent": self._total_sent,
                "items_sent": self._total_items_sent,
                "failed_count": self._failed_count,
                "skipped_count": self._skipped_count,
            },
        )
        self._checkpoint_writes += 1

    def _activity_to_payload(self, activity: AgentActivity) -> dict[str, Any]:
        return {
            "platform": activity.platform,
            "agent_id": activity.agent_id,
            "agent_name": activity.agent_name,
            "action_type": activity.action_type,
            "action_args": dict(activity.action_args or {}),
            "round_num": activity.round_num,
            "timestamp": activity.timestamp,
        }

    def _activity_to_document(self, activity: AgentActivity, index: int) -> GraphDocument | None:
        source_node_id = f"agent_{activity.agent_id}"
        source_entity = GraphEntity(
            node_id=source_node_id,
            name=activity.agent_name or f"agent_{activity.agent_id}",
            entity_type="person",
        )

        relation_type, target_name, target_type, fact = self._describe_activity(activity)
        if relation_type is None:
            return None

        target_node_id = f"{relation_type.lower()}_{activity.round_num}_{index}"
        target_entity = GraphEntity(
            node_id=target_node_id,
            name=target_name,
            entity_type=target_type,
        )
        return GraphDocument(
            graph_id=self.graph_id,
            chunk_id=f"sim_{activity.round_num}_{index}",
            text=fact,
            entities=[source_entity, target_entity],
            relations=[
                GraphRelation(
                    edge_id=f"sim_edge_{activity.round_num}_{index}",
                    source_node_id=source_node_id,
                    target_node_id=target_node_id,
                    relation_type=relation_type,
                    fact=fact,
                    evidence_text=fact,
                )
            ],
        )

    def _describe_activity(self, activity: AgentActivity) -> tuple[str | None, str, str, str]:
        args = activity.action_args or {}
        if activity.action_type == "FOLLOW":
            target_name = args.get("target_user_name", "未知对象")
            fact = f"{activity.agent_name} 关注了 {target_name}"
            return "FOLLOWS", target_name, "person", fact
        if activity.action_type == "LIKE_POST":
            target_name = args.get("post_author_name", "一条帖子")
            fact = f"{activity.agent_name} 点赞了 {target_name} 的帖子"
            return "LIKES_POST", target_name, "post", fact
        if activity.action_type == "CREATE_POST":
            content = args.get("content", "") or "新帖子"
            fact = f"{activity.agent_name} 发布了帖子：{content}"
            return "AUTHORED_POST", content[:80], "post", fact
        if activity.action_type == "CREATE_COMMENT":
            content = args.get("content", "") or "新评论"
            fact = f"{activity.agent_name} 发表了评论：{content}"
            return "AUTHORED_COMMENT", content[:80], "comment", fact
        return "RELATED_TO", args.get("target_user_name", activity.platform), "event", f"{activity.agent_name} 执行了 {activity.action_type}"


class LocalGraphMemoryManager:
    _updaters: dict[str, LocalGraphMemoryUpdater] = {}
    _lock = threading.Lock()
    _stop_all_done = False

    @classmethod
    def create_updater(cls, simulation_id: str, graph_id: str) -> LocalGraphMemoryUpdater:
        with cls._lock:
            if simulation_id in cls._updaters:
                cls._updaters[simulation_id].stop()
            updater = LocalGraphMemoryUpdater(
                graph_id=graph_id,
                graph_store=create_graph_store(),
                memory_runtime=build_memory_runtime(Config.get_graph_stack_settings()),
            )
            updater.start()
            cls._updaters[simulation_id] = updater
            return updater

    @classmethod
    def get_updater(cls, simulation_id: str) -> Optional[LocalGraphMemoryUpdater]:
        return cls._updaters.get(simulation_id)

    @classmethod
    def stop_updater(cls, simulation_id: str):
        with cls._lock:
            updater = cls._updaters.pop(simulation_id, None)
            if updater is not None:
                updater.stop()

    @classmethod
    def stop_all(cls):
        if cls._stop_all_done:
            return
        cls._stop_all_done = True
        with cls._lock:
            for simulation_id, updater in list(cls._updaters.items()):
                try:
                    updater.stop()
                finally:
                    cls._updaters.pop(simulation_id, None)

    @classmethod
    def get_all_stats(cls) -> dict[str, dict[str, Any]]:
        return {simulation_id: updater.get_stats() for simulation_id, updater in cls._updaters.items()}
