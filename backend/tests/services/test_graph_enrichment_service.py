from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.services.graph_enrichment_service import GraphEnrichmentService


def _degree(node_ids, edges):
    result = {node_id: 0 for node_id in node_ids}
    for edge in edges:
        result[edge.source_node_id] += 1
        result[edge.target_node_id] += 1
    return result


def test_enrichment_connects_isolated_nodes_and_adds_summaries():
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多子爵在泰拉尔巴参加战争。分裂象征人性的破裂。",
        entities=[
            GraphEntity(node_id="person:梅达多子爵", name="梅达多子爵", entity_type="person"),
            GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
            GraphEntity(node_id="concept:分裂", name="分裂", entity_type="concept"),
            GraphEntity(node_id="role:子爵", name="子爵", entity_type="role"),
        ],
        relations=[
            GraphRelation(
                edge_id="edge_1",
                source_node_id="person:梅达多子爵",
                target_node_id="event:战争",
                relation_type="PARTICIPATES_IN",
                fact="梅达多子爵参加战争",
                evidence_text="梅达多子爵在泰拉尔巴参加战争。",
            )
        ],
    )

    result = GraphEnrichmentService().enrich_documents("graph_demo", [document])
    nodes = {node.node_id: node for node in result[0].entities}
    edges = result[0].relations
    degree = _degree(nodes.keys(), edges)

    assert all(value > 0 for value in degree.values())
    assert any(edge.relation_type == "SYMBOLIZES" for edge in edges)
    assert any(edge.relation_type == "ASSOCIATED_WITH" for edge in edges)
    assert all(node.summary for node in nodes.values())


def test_enrichment_does_not_duplicate_existing_connected_edges():
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多子爵参加战争。",
        entities=[
            GraphEntity(node_id="person:梅达多子爵", name="梅达多子爵", entity_type="person"),
            GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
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

    result = GraphEnrichmentService().enrich_documents("graph_demo", [document])

    assert len(result[0].relations) == 1
    assert all(node.summary for node in result[0].entities)
