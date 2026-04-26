from scripts.run_real_project_graph_smoke import run_real_project_graph_flow


def test_real_project_graph_flow_builds_and_reads_same_graph():
    report = run_real_project_graph_flow()

    assert report["build_status"] == "completed"
    assert report["node_count"] > 0
    assert report["statistics_ok"] is True
    assert report["search_count"] > 0


def test_real_project_graph_flow_can_run_via_graphiti_backend():
    report = run_real_project_graph_flow(runtime_backend="graphiti")

    assert report["runtime_backend"] == "graphiti"
    assert report["statistics_ok"] is True


def test_real_project_graph_flow_can_run_via_graphiti_sidecar_backend():
    report = run_real_project_graph_flow(runtime_backend="graphiti_sidecar")

    assert report["runtime_backend"] == "graphiti_sidecar"
    assert report["statistics_ok"] is True
    assert report["bridge_mode"] == "sidecar"


def test_real_project_flow_matches_plan_acceptance_shape():
    report = run_real_project_graph_flow()

    assert report["build_status"] == "completed"
    assert report["statistics_ok"] is True
    assert report["search_count"] > 0
    assert report["invalid_edge_count"] == 0
