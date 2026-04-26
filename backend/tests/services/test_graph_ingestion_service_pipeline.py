from app.graph_store.factory import create_graph_store
from app.services.graph_ingestion_service import GraphIngestionService


def test_ingestion_service_persists_prebuilt_graph_document():
    service = GraphIngestionService(graph_store=create_graph_store())
    graph_document = {
        "nodes": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person"}],
        "edges": [],
    }

    result = service.persist_graph_document(
        graph_id="graph_prebuilt",
        graph_name="Prebuilt Graph",
        graph_document=graph_document,
        ontology={"entity_types": [], "edge_types": []},
    )

    assert result.graph_id == "graph_prebuilt"
    assert result.node_count == 1


def test_ingestion_service_build_graph_keeps_compatibility_wrapper():
    service = GraphIngestionService(graph_store=create_graph_store())
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}, {"name": "title", "attributes": []}],
        "edge_types": [{"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"}],
    }

    result = service.build_graph(
        graph_id="graph_compat",
        graph_name="Compat Graph",
        text="梅达多继承了家族头衔。",
        ontology=ontology,
        chunk_size=100,
        chunk_overlap=0,
    )

    assert result.graph_id == "graph_compat"
    assert result.node_count >= 2
