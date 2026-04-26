from scripts.run_graphiti_isolated_runtime_flow import run_graphiti_isolated_runtime_flow


def test_graphiti_isolated_runtime_persists_and_reads_same_graph_snapshot():
    report = run_graphiti_isolated_runtime_flow()

    assert report["build_status"] == "completed"
    assert report["statistics_ok"] is True
    assert report["search_count"] > 0
