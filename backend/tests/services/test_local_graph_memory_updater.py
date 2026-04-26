from app.graph_store.factory import create_graph_store
from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.services.local_graph_memory_updater import AgentActivity, LocalGraphMemoryManager, LocalGraphMemoryUpdater


def test_memory_updater_converts_activity_into_graph_document():
    store = create_graph_store()
    updater = LocalGraphMemoryUpdater(graph_id="graph_demo", graph_store=store)
    updater.add_activity(
        AgentActivity(
            platform="twitter",
            agent_id=1,
            agent_name="梅达多",
            action_type="FOLLOW",
            action_args={"target_user_name": "家族顾问"},
            round_num=1,
            timestamp="2026-04-21T02:30:00+08:00",
        )
    )
    updater.flush()

    snapshot = store.get_graph_snapshot("graph_demo")
    assert any(edge.relation_type == "FOLLOWS" for edge in snapshot.edges)
    assert any(node.name == "家族顾问" for node in snapshot.nodes)


class _StubMemoryRuntime:
    def __init__(self):
        self.saved = []

    def save(self, graph_id: str, payload: dict):
        self.saved.append((graph_id, payload))
        return {"graph_id": graph_id, "checkpoint_id": payload.get("checkpoint")}


class _NoopSimulationOrchestrator:
    def persist_batch(self, **kwargs):
        return {"checkpoint_id": "noop", "batch_size": len(kwargs.get("activities", []))}


def test_memory_updater_writes_checkpoint_to_memory_runtime():
    store = create_graph_store()
    memory_runtime = _StubMemoryRuntime()
    updater = LocalGraphMemoryUpdater(
        graph_id="graph_demo",
        graph_store=store,
        memory_runtime=memory_runtime,
    )
    updater.add_activity(
        AgentActivity(
            platform="twitter",
            agent_id=1,
            agent_name="梅达多",
            action_type="FOLLOW",
            action_args={"target_user_name": "家族顾问"},
            round_num=1,
            timestamp="2026-04-21T02:30:00+08:00",
        )
    )

    updater.flush()

    assert len(memory_runtime.saved) == 1
    graph_id, payload = memory_runtime.saved[0]
    assert graph_id == "graph_demo"
    assert payload["metadata"]["source"] == "simulation_writeback"
    assert payload["metadata"]["batch_size"] == 1
    assert payload["metadata"]["orchestrator"] == "simulation_memory"
    assert payload["statistics"]["total_activities"] == 1
    assert payload["statistics"]["items_sent"] == 1
    assert updater.get_stats()["checkpoint_writes"] == 1


def test_memory_update_recomputes_summaries_for_appended_activity():
    store = create_graph_store()
    store.replace_graph(
        "graph_demo",
        [
            GraphDocument(
                graph_id="graph_demo",
                chunk_id="seed",
                text="梅达多子爵参加战争。",
                entities=[
                    GraphEntity(node_id="agent_1", name="梅达多子爵", entity_type="person", summary="旧简介"),
                    GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
                ],
                relations=[
                    GraphRelation(
                        edge_id="edge_seed",
                        source_node_id="agent_1",
                        target_node_id="event:战争",
                        relation_type="PARTICIPATES_IN",
                        fact="梅达多子爵参加战争",
                        evidence_text="梅达多子爵参加战争。",
                    )
                ],
            )
        ],
    )
    updater = LocalGraphMemoryUpdater(
        graph_id="graph_demo",
        graph_store=store,
        memory_runtime=_StubMemoryRuntime(),
        simulation_orchestrator=_NoopSimulationOrchestrator(),
    )

    updater.add_activity(
        AgentActivity(
            platform="twitter",
            agent_id=1,
            agent_name="梅达多子爵",
            action_type="CREATE_POST",
            action_args={"content": "发布了帖子：战争之后需要重新理解完整性"},
            round_num=2,
            timestamp="2026-04-21T02:30:00+08:00",
        )
    )
    updater.flush()

    snapshot = store.get_graph_snapshot("graph_demo")

    assert all(node.summary for node in snapshot.nodes)
    assert any("发布了帖子" in node.summary for node in snapshot.nodes if node.node_id == "agent_1")


def test_memory_manager_wires_runtime_backed_updater(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_SCAFFOLD_ENABLED", "1")
    monkeypatch.setenv("GRAPH_MEMORY_RUNTIME_BACKEND", "langgraph")

    updater = LocalGraphMemoryManager.create_updater("sim-demo", "graph_demo_manager")
    try:
        updater.add_activity(
            AgentActivity(
                platform="twitter",
                agent_id=2,
                agent_name="好心子爵",
                action_type="CREATE_POST",
                action_args={"content": "家族需要新的秩序"},
                round_num=2,
                timestamp="2026-04-23T10:00:00+08:00",
            )
        )
        updater.flush()

        state = updater.memory_runtime.load("graph_demo_manager")
        payload = updater.memory_runtime.get_payload("graph_demo_manager")

        assert state.checkpoint_id is not None
        assert payload["metadata"]["source"] == "simulation_writeback"
        assert payload["metadata"]["orchestrator"] == "simulation_memory"
        assert payload["statistics"]["items_sent"] == 1
        assert updater.get_stats()["checkpoint_writes"] == 1
    finally:
        LocalGraphMemoryManager.stop_updater("sim-demo")
