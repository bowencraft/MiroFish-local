from app.graph_store.types import GraphEntity, GraphRelation, GraphSnapshot


def test_graph_snapshot_to_dict_includes_frontend_compatibility_fields():
    snapshot = GraphSnapshot(
        graph_id="graph_demo",
        nodes=[
            GraphEntity(
                node_id="person:medardo",
                name="梅达多",
                entity_type="person",
                aliases=["梅达多子爵"],
                summary="梅达多是泰拉尔巴子爵。",
                attributes={"role": "protagonist"},
            )
        ],
        edges=[
            GraphRelation(
                edge_id="edge_1",
                source_node_id="person:medardo",
                target_node_id="event:war",
                relation_type="PARTICIPATES_IN",
                fact="梅达多参加战争",
                evidence_text="梅达多参加战争。",
            )
        ],
    )

    payload = snapshot.to_dict()

    assert payload["nodes"][0]["node_id"] == "person:medardo"
    assert payload["nodes"][0]["uuid"] == "person:medardo"
    assert payload["nodes"][0]["entity_type"] == "person"
    assert payload["nodes"][0]["labels"] == ["Entity", "person"]
    assert payload["nodes"][0]["summary"] == "梅达多是泰拉尔巴子爵。"
    assert payload["nodes"][0]["attributes"] == {"role": "protagonist"}
    assert payload["edges"][0]["source_node_id"] == "person:medardo"
    assert payload["edges"][0]["source_node_uuid"] == "person:medardo"
    assert payload["edges"][0]["target_node_uuid"] == "event:war"
    assert payload["edges"][0]["relation_type"] == "PARTICIPATES_IN"
    assert payload["edges"][0]["fact_type"] == "PARTICIPATES_IN"
