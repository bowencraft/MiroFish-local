from scripts.run_real_case_output_report import build_real_case_output_report


def test_calvino_real_case_output_quality():
    report = build_real_case_output_report()["calvino"]

    assert report["person_node_count"] >= 12
    assert report["duplicate_name_clusters"] <= 2
    assert report["noisy_person_nodes"] <= 2
    assert report["meaningful_edge_count"] >= 3
    assert report["llm_enhancement_used"] in {True, False}


def test_smoke_text_output_quality():
    report = build_real_case_output_report()["smoke"]

    assert report["node_count"] >= 4
    assert report["edge_count"] >= 2
    assert report["title_node_count"] >= 1
    assert report["invalid_edge_count"] == 0
    assert "梅达多" in report["person_names"]
    assert "阿达尔达" in report["person_names"]


def test_calvino_real_case_has_at_least_two_meaningful_edges():
    report = build_real_case_output_report()["calvino"]

    assert report["meaningful_edge_count"] >= 3
    assert report["related_to_only_ratio"] < 0.75
