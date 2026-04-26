import json
import sys

from app.graph_store.factory import create_graph_store
from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.services.graph_query_service import GraphQueryService
from app.services.graphiti_runtime import (
    GraphitiIngestionAdapter,
    GraphitiRuntimeSettings,
    GraphitiSearchAdapter,
    resolve_graphiti_dependency_status,
)


class _FakeIngestionService:
    def persist_graph_document(self, *, graph_id: str, graph_name: str, graph_document: dict, ontology: dict):
        return {
            "graph_id": graph_id,
            "graph_name": graph_name,
            "node_count": len(graph_document["nodes"]),
            "edge_count": len(graph_document["edges"]),
            "ontology": ontology,
        }


def test_graphiti_dependency_status_requires_isolated_mode():
    status = resolve_graphiti_dependency_status()

    assert status["conflict_detected"] is True
    assert status["recommended_mode"] == "isolated"
    assert status["camel_oasis_neo4j"] == "5.23.0"
    assert status["graphiti_min_neo4j"] == "5.26.0"


def test_graphiti_ingestion_adapter_preserves_fallback_contract():
    adapter = GraphitiIngestionAdapter(
        runtime_settings=GraphitiRuntimeSettings(
            uri="bolt://127.0.0.1:17687",
            database="neo4j",
            llm_model="openai:gpt-4o-mini",
        ),
        fallback_ingestion_service=_FakeIngestionService(),
    )

    result = adapter.persist_graph_document(
        graph_id="graph_demo",
        graph_name="Demo",
        graph_document={"nodes": [{"id": "n1"}], "edges": []},
        ontology={"entity_types": [], "edge_types": []},
    )

    assert result.graph_id == "graph_demo"
    assert adapter.backend_status()["recommended_mode"] == "isolated"


def test_graphiti_search_adapter_uses_local_query_service_until_cutover():
    store = create_graph_store()
    store.replace_graph(
        "graph_demo",
        [
            GraphDocument(
                graph_id="graph_demo",
                chunk_id="chunk_1",
                text="梅达多继承了家族头衔。",
                entities=[
                    GraphEntity(node_id="n1", name="梅达多", entity_type="person"),
                    GraphEntity(node_id="n2", name="家族头衔", entity_type="title"),
                ],
                relations=[
                    GraphRelation(
                        edge_id="e1",
                        source_node_id="n1",
                        target_node_id="n2",
                        relation_type="INHERITS",
                        fact="梅达多继承了家族头衔。",
                        evidence_text="梅达多继承了家族头衔。",
                    )
                ],
            )
        ],
    )
    fallback = GraphQueryService(graph_store=store)
    adapter = GraphitiSearchAdapter(
        runtime_settings=GraphitiRuntimeSettings(
            uri="bolt://127.0.0.1:17687",
            database="neo4j",
            llm_model="openai:gpt-4o-mini",
        ),
        fallback_query_service=fallback,
    )

    stats = adapter.get_graph_statistics("graph_demo")
    search = adapter.search_graph("graph_demo", "继承 头衔")

    assert stats["total_edges"] == 1
    assert search["total_count"] == 1
    assert adapter.backend_status()["conflict_detected"] is True


def test_graphiti_ingestion_adapter_can_execute_isolated_bridge(tmp_path):
    helper = tmp_path / "graphiti_helper.py"
    helper.write_text(
        "\n".join(
            [
                "import json, sys",
                "payload = json.loads(sys.stdin.read())",
                "assert payload['action'] == 'persist_graph_document'",
                "print(json.dumps({'graph_id': payload['graph_id'], 'graph_name': payload['graph_name'], 'node_count': len(payload['graph_document']['nodes']), 'edge_count': len(payload['graph_document']['edges']), 'bridge': 'isolated'}))",
            ]
        ),
        encoding="utf-8",
    )
    adapter = GraphitiIngestionAdapter(
        runtime_settings=GraphitiRuntimeSettings(
            uri="bolt://127.0.0.1:17687",
            database="neo4j",
            llm_model="openai:gpt-4o-mini",
            python_bin=sys.executable,
            helper_script=str(helper),
        ),
        fallback_ingestion_service=_FakeIngestionService(),
    )

    result = adapter.persist_graph_document(
        graph_id="graph_demo",
        graph_name="Demo",
        graph_document={"nodes": [{"id": "n1"}], "edges": []},
        ontology={"entity_types": [], "edge_types": []},
    )

    assert result.graph_id == "graph_demo"
    assert result.node_count == 1


def test_graphiti_search_adapter_can_execute_isolated_bridge(tmp_path):
    helper = tmp_path / "graphiti_helper.py"
    helper.write_text(
        "\n".join(
            [
                "import json, sys",
                "payload = json.loads(sys.stdin.read())",
                "if payload['action'] == 'get_graph_statistics':",
                "    print(json.dumps({'graph_id': payload['graph_id'], 'total_nodes': 2, 'total_edges': 1, 'bridge': 'isolated'}))",
                "else:",
                "    print(json.dumps({'facts': ['梅达多继承了家族头衔。'], 'edges': [], 'nodes': [], 'query': payload['query'], 'total_count': 1, 'bridge': 'isolated'}))",
            ]
        ),
        encoding='utf-8',
    )
    adapter = GraphitiSearchAdapter(
        runtime_settings=GraphitiRuntimeSettings(
            uri="bolt://127.0.0.1:17687",
            database="neo4j",
            llm_model="openai:gpt-4o-mini",
            python_bin=sys.executable,
            helper_script=str(helper),
        ),
        fallback_query_service=GraphQueryService(graph_store=create_graph_store()),
    )

    stats = adapter.get_graph_statistics("graph_demo")
    search = adapter.search_graph("graph_demo", "继承 头衔")

    assert stats["bridge"] == "isolated"
    assert search["bridge"] == "isolated"
    assert search["total_count"] == 1
