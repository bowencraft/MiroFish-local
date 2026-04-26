from __future__ import annotations

import json
from pathlib import Path

from ...graph_store.factory import create_graph_store
from ..graph_product.build_product import create_graph_build_product
from ..graph_product.models import GraphBuildRequest
from .evaluators import GraphQualityEvaluator


FIXTURE_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "tests" / "fixtures" / "graph_bad_cases"


def run_fixture_suite(fixture_names: set[str] | None = None) -> dict:
    product = create_graph_build_product(graph_store=create_graph_store())
    evaluator = GraphQualityEvaluator()

    selected = sorted(path for path in FIXTURE_ROOT.iterdir() if path.is_dir() and (fixture_names is None or path.name in fixture_names))
    summaries = []
    overall_pass = True
    for case_dir in selected:
        input_payload = json.loads((case_dir / "input.json").read_text(encoding="utf-8"))
        expected = json.loads((case_dir / "expected_quality.json").read_text(encoding="utf-8"))
        request = GraphBuildRequest(
            graph_id=f"eval_{case_dir.name}",
            graph_name=input_payload["graph_name"],
            text=input_payload["text"],
            ontology=input_payload["ontology"],
            chunk_size=100,
            chunk_overlap=0,
        )
        result = product.build(request)
        metrics = evaluator.evaluate(
            nodes=[{"name": node.name, "entity_type": node.entity_type} for node in result.nodes],
            edges=[{"relation_type": edge.relation_type, "fact": edge.fact} for edge in result.edges],
            expected=expected,
        )
        summaries.append({"fixture": case_dir.name, **metrics})
        overall_pass = overall_pass and metrics["passes"]

    return {
        "passes": overall_pass,
        "fixture_count": len(summaries),
        "summaries": summaries,
    }


def run_calvino_eval() -> dict:
    return run_fixture_suite({"calvino_medardo_report"})
