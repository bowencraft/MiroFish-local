from __future__ import annotations

import json
from pathlib import Path

from app.graph_store.factory import create_graph_store
from app.services.chinese_ie.quality_reports import run_fixture_suite
from app.services.graph_ingestion_service import GraphIngestionService


FIXTURE_BASE = Path(__file__).resolve().parent.parent / "fixtures" / "graph_bad_cases"


def test_medardo_bad_case_regression_fixture_passes():
    fixture_root = FIXTURE_BASE / "medardo_inheritance"
    input_payload = json.loads((fixture_root / "input.json").read_text(encoding="utf-8"))
    expected = json.loads((fixture_root / "expected_quality.json").read_text(encoding="utf-8"))

    service = GraphIngestionService(graph_store=create_graph_store())
    result = service.build_graph(
        graph_id="graph_bad_case_medardo",
        graph_name=input_payload["graph_name"],
        text=input_payload["text"],
        ontology=input_payload["ontology"],
        chunk_size=100,
        chunk_overlap=0,
    )

    from app.services.chinese_ie.evaluators import GraphQualityEvaluator

    evaluator = GraphQualityEvaluator()
    metrics = evaluator.evaluate(
        nodes=[
            {"name": node.name, "entity_type": node.entity_type}
            for node in result.nodes
        ],
        edges=[
            {"relation_type": edge.relation_type, "fact": edge.fact}
            for edge in result.edges
        ],
        expected=expected,
    )

    assert metrics["passes"] is True


def test_all_bad_case_fixtures_meet_minimum_relation_quality():
    fixture_names = {"medardo_inheritance", "family_succession", "political_network"}
    report = run_fixture_suite(fixture_names)

    assert report["passes"] is True
    assert report["fixture_count"] == 3
