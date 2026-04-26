from app.graph_store.factory import create_graph_store
from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.services.graph_query_service import GraphQueryService


def test_query_service_returns_filtered_entities_and_facts():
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
    service = GraphQueryService(graph_store=store)

    entities = service.get_entities_by_type("graph_demo", "person")
    search = service.search_graph("graph_demo", query="继承 头衔")

    assert entities[0]["name"] == "梅达多"
    assert search["total_count"] == 1
    assert search["facts"][0] == "梅达多继承了家族头衔。"
