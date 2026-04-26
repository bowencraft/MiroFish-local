from app.graph_store.factory import create_graph_store
from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.services.graph_ingestion_service import GraphIngestionService


def _degree(node_ids, edges):
    result = {node_id: 0 for node_id in node_ids}
    for edge in edges:
        result[edge.source_node_id] += 1
        result[edge.target_node_id] += 1
    return result


def test_ingestion_service_builds_graph_from_text():
    service = GraphIngestionService(graph_store=create_graph_store())
    ontology = {
        "entity_types": [
            {"name": "person", "attributes": []},
            {"name": "title", "attributes": []},
        ],
        "edge_types": [
            {
                "name": "INHERITS",
                "source_entity_type": "person",
                "target_entity_type": "title",
            }
        ],
    }

    result = service.build_graph(
        graph_id="graph_demo",
        graph_name="Demo Graph",
        text="梅达多继承了家族头衔。",
        ontology=ontology,
        chunk_size=100,
        chunk_overlap=0,
    )

    assert result.graph_id == "graph_demo"
    assert result.node_count >= 2
    assert any(edge.relation_type == "INHERITS" for edge in result.edges)


def test_persist_graph_document_enriches_isolated_nodes_and_summaries():
    store = create_graph_store()
    service = GraphIngestionService(graph_store=store)
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多子爵参加战争。分裂是核心主题。",
        entities=[
            GraphEntity(node_id="person:梅达多子爵", name="梅达多子爵", entity_type="person"),
            GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
            GraphEntity(node_id="concept:分裂", name="分裂", entity_type="concept"),
        ],
        relations=[
            GraphRelation(
                edge_id="edge_1",
                source_node_id="person:梅达多子爵",
                target_node_id="event:战争",
                relation_type="PARTICIPATES_IN",
                fact="梅达多子爵参加战争",
                evidence_text="梅达多子爵参加战争。",
            )
        ],
    )

    service.persist_graph_document(
        graph_id="graph_demo",
        graph_name="Demo",
        graph_document={"documents": [document]},
        ontology={},
    )
    snapshot = store.get_graph_snapshot("graph_demo")
    degree = _degree([node.node_id for node in snapshot.nodes], snapshot.edges)

    assert all(value > 0 for value in degree.values())
    assert all(node.summary for node in snapshot.nodes)
