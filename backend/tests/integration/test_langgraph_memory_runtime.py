from app.config import Config
from app.services.graph_product.read_product import GraphReadProduct
from app.services.memory_runtime import LANGMEM_AVAILABLE, SimulationMemoryOrchestrator, build_memory_runtime


class _FakeQueryService:
    def get_entity_summary(self, graph_id: str, entity_id: str):
        return {"graph_id": graph_id, "entity_id": entity_id}

    def search_graph(self, graph_id: str, query: str, limit: int = 10):
        return {"graph_id": graph_id, "query": query, "limit": limit}

    def list_nodes(self, graph_id: str):
        return []

    def list_edges(self, graph_id: str, include_temporal: bool = True):
        return []

    def get_node(self, graph_id: str, node_uuid: str):
        return None

    def get_node_edges(self, graph_id: str, node_uuid: str):
        return []

    def get_entities_by_type(self, graph_id: str, entity_type: str):
        return []

    def get_graph_statistics(self, graph_id: str):
        return {"graph_id": graph_id, "total_nodes": 0, "total_edges": 0}

    def get_simulation_context(self, graph_id: str, simulation_requirement: str, limit: int = 30):
        return {"graph_id": graph_id, "simulation_requirement": simulation_requirement, "limit": limit}


def test_langgraph_memory_runtime_persists_and_reads_checkpoint_state(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_SCAFFOLD_ENABLED", "1")
    monkeypatch.setenv("GRAPH_MEMORY_RUNTIME_BACKEND", "langgraph")

    runtime = build_memory_runtime(Config.get_graph_stack_settings())
    state = runtime.save(
        graph_id="graph_demo",
        payload={"checkpoint": "c1", "metadata": {"source": "integration"}},
    )

    loaded = runtime.load("graph_demo")
    payload = runtime.get_payload("graph_demo")

    assert state.checkpoint_id == "c1"
    assert loaded.checkpoint_id == "c1"
    assert loaded.metadata["source"] == "integration"
    assert payload["checkpoint"] == "c1"


def test_graph_read_product_uses_runtime_backed_memory_state(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_SCAFFOLD_ENABLED", "1")
    monkeypatch.setenv("GRAPH_MEMORY_RUNTIME_BACKEND", "langgraph")

    runtime = build_memory_runtime(Config.get_graph_stack_settings())
    runtime.save(
        graph_id="graph_demo",
        payload={"checkpoint": "c2", "metadata": {"source": "read_product"}},
    )
    product = GraphReadProduct(_FakeQueryService(), memory_runtime=runtime)

    state = product.get_memory_state("graph_demo")

    assert state.checkpoint_id == "c2"
    assert state.metadata["source"] == "read_product"


def test_langmem_backend_falls_back_cleanly_when_package_missing(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_SCAFFOLD_ENABLED", "1")
    monkeypatch.setenv("GRAPH_MEMORY_RUNTIME_BACKEND", "langmem")

    runtime = build_memory_runtime(Config.get_graph_stack_settings())
    runtime.save(
        graph_id="graph_demo",
        payload={"checkpoint": "c3", "metadata": {"langmem_available": LANGMEM_AVAILABLE}},
    )

    state = runtime.load("graph_demo")

    assert state.checkpoint_id == "c3"


def test_simulation_orchestrator_uses_runtime_for_writeback(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_SCAFFOLD_ENABLED", "1")
    monkeypatch.setenv("GRAPH_MEMORY_RUNTIME_BACKEND", "langgraph")

    runtime = build_memory_runtime(Config.get_graph_stack_settings())
    orchestrator = SimulationMemoryOrchestrator(runtime)

    report = orchestrator.persist_batch(
        graph_id="graph_demo",
        batch_index=1,
        activities=[{"agent_name": "梅达多", "action_type": "FOLLOW"}],
        statistics={"total_activities": 1, "items_sent": 1},
    )
    payload = runtime.get_payload("graph_demo")

    assert report["checkpoint_id"] == "simulation_batch_1"
    assert report["backend"] == "langgraph"
    assert payload["metadata"]["orchestrator"] == "simulation_memory"
