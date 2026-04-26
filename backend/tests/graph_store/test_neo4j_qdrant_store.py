from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.graph_store.factory import create_graph_store


def test_graph_store_round_trip_uses_local_backend():
    writer_store = create_graph_store()
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多继承了家族头衔。",
        entities=[
            GraphEntity(node_id="n_medardo", name="梅达多", entity_type="person", aliases=["梅达多子爵"]),
            GraphEntity(node_id="n_title", name="家族头衔", entity_type="title"),
        ],
        relations=[
            GraphRelation(
                edge_id="e_inherits",
                source_node_id="n_medardo",
                target_node_id="n_title",
                relation_type="INHERITS",
                fact="梅达多继承了家族头衔。",
                evidence_text="梅达多继承了家族头衔。",
            )
        ],
    )

    writer_store.replace_graph(graph_id="graph_demo", documents=[document])

    reader_store = create_graph_store()
    snapshot = reader_store.get_graph_snapshot("graph_demo")

    assert snapshot.node_count == 2
    assert snapshot.edge_count == 1
    assert snapshot.edges[0].relation_type == "INHERITS"
