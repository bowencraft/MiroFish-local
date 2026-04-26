from app.services.chinese_ie.evaluators import GraphQualityEvaluator


def test_graph_quality_evaluator_flags_duplicate_character_clusters():
    evaluator = GraphQualityEvaluator()
    metrics = evaluator.evaluate(
        nodes=[
            {"name": "梅达多", "entity_type": "person"},
            {"name": "梅达多子爵", "entity_type": "person"},
            {"name": "阿达尔达", "entity_type": "person"},
        ],
        edges=[],
        expected={"max_duplicate_name_clusters": 0, "min_edge_count": 1},
    )

    assert metrics["passes"] is False
    assert metrics["duplicate_name_clusters"] == 1
