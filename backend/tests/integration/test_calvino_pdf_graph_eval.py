from scripts.build_calvino_pdf_fixture import build_calvino_pdf_fixture
from app.services.chinese_ie.quality_reports import run_calvino_eval, run_fixture_suite


def test_calvino_pdf_fixture_builder_extracts_nonempty_text():
    payload = build_calvino_pdf_fixture()

    assert payload["graph_id"] == "graph_calvino_medardo_report"
    assert "梅达多" in payload["text"]
    assert len(payload["text"]) > 3000


def test_calvino_pdf_fixture_meets_high_complexity_quality_floor():
    report = run_calvino_eval()

    assert report["passes"] is True
    assert report["summaries"][0]["person_node_count"] >= 10
    assert report["summaries"][0]["relation_density"] > 0.04
