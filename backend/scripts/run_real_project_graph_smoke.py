from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from app.graph_store.factory import create_graph_store
from app.services.graph_product.build_product import create_graph_build_product
from app.services.graph_product.models import GraphBuildRequest
from app.services.graph_product.read_product import GraphReadProduct
from app.services.graph_query_service import GraphQueryService

_SMOKE_ONTOLOGY = {
    "entity_types": [
        {"name": "person", "attributes": []},
        {"name": "title", "attributes": []},
        {"name": "event", "attributes": []},
    ],
    "edge_types": [
        {"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"},
        {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
    ],
}


@contextmanager
def _temporary_env(updates: dict[str, str]):
    original = {key: os.environ.get(key) for key in updates}
    try:
        for key, value in updates.items():
            os.environ[key] = value
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def run_real_project_graph_flow(runtime_backend: str = "graph_store") -> dict:
    if runtime_backend == "graphiti_sidecar":
        return _run_graphiti_sidecar_real_project_graph_flow()
    if runtime_backend == "graphiti":
        return _run_graphiti_real_project_graph_flow()
    return _run_local_real_project_graph_flow(runtime_backend)


def _run_local_real_project_graph_flow(runtime_backend: str) -> dict:
    graph_store = create_graph_store()
    product = create_graph_build_product(graph_store=graph_store)
    request = GraphBuildRequest(
        graph_id="graph_real_project_smoke",
        graph_name="Real Project Smoke",
        text="梅达多继承了泰拉尔巴家族的头衔。阿达尔达反对这次继承，并与梅达多发生争执。家族长老宣布继承仪式开始。",
        ontology=_SMOKE_ONTOLOGY,
        chunk_size=120,
        chunk_overlap=0,
    )
    result = product.build(request)
    read_product = GraphReadProduct(GraphQueryService(graph_store=graph_store))
    stats = read_product.get_graph_statistics(result.graph_id)
    search = read_product.search_graph(result.graph_id, query="继承 争执")
    invalid_edge_count = _count_invalid_edges(result=result, ontology=_SMOKE_ONTOLOGY)
    person_names = [node.name for node in getattr(result, "nodes", []) if node.entity_type == "person"]
    relation_types = [edge.relation_type for edge in getattr(result, "edges", [])]

    return {
        "build_status": "completed",
        "graph_id": result.graph_id,
        "runtime_backend": runtime_backend,
        "node_count": stats["total_nodes"],
        "edge_count": stats["total_edges"],
        "statistics_ok": stats["total_nodes"] > 0 and stats["total_edges"] > 0,
        "search_count": search["total_count"],
        "invalid_edge_count": invalid_edge_count,
        "person_names": person_names,
        "relation_types": relation_types,
    }


def _run_graphiti_real_project_graph_flow() -> dict:
    helper_script = Path("/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_isolated_bridge.py")
    with NamedTemporaryFile(prefix="mirofish-graphiti-state-", suffix=".json") as tmp_file:
        with _temporary_env(
            {
                "GRAPH_RUNTIME_BACKEND": os.environ.get("GRAPH_RUNTIME_BACKEND", "graphiti"),
                "GRAPHITI_EXECUTION_MODE": "isolated",
                "GRAPHITI_PYTHON_BIN": sys.executable,
                "GRAPHITI_HELPER_SCRIPT": str(helper_script),
                "GRAPHITI_STATE_FILE": tmp_file.name,
            }
        ):
            report = _run_local_real_project_graph_flow(os.environ.get("GRAPH_RUNTIME_BACKEND", "graphiti"))
    report["bridge_mode"] = "isolated"
    return report


def _run_graphiti_sidecar_real_project_graph_flow() -> dict:
    sidecar_script = Path("/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_sidecar.py")
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]
    sidecar_url = f"http://{host}:{port}"
    process = subprocess.Popen(
        [sys.executable, str(sidecar_script), "--host", host, "--port", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_for_sidecar(sidecar_url)
        with _temporary_env(
            {
                "GRAPH_RUNTIME_BACKEND": "graphiti_sidecar",
                "GRAPHITI_SIDECAR_URL": sidecar_url,
                "GRAPHITI_SIDECAR_TIMEOUT_SECONDS": "10",
            }
        ):
            report = _run_local_real_project_graph_flow("graphiti_sidecar")
        report["bridge_mode"] = "sidecar"
        return report
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def _wait_for_sidecar(sidecar_url: str) -> None:
    import urllib.request

    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{sidecar_url}/health", timeout=1) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError("Graphiti sidecar failed to become healthy")


def main():
    runtime_backend = os.environ.get("GRAPH_RUNTIME_BACKEND", "graph_store")
    print(json.dumps(run_real_project_graph_flow(runtime_backend=runtime_backend), ensure_ascii=False))


def _count_invalid_edges(*, result, ontology: dict) -> int:
    if not hasattr(result, "nodes") or not hasattr(result, "edges"):
        return 0
    node_types = {node.node_id: node.entity_type for node in result.nodes}
    edge_specs = {
        edge_type["name"]: (
            edge_type.get("source_entity_type"),
            edge_type.get("target_entity_type"),
        )
        for edge_type in ontology.get("edge_types", [])
        if edge_type.get("name")
    }
    invalid_count = 0
    for edge in result.edges:
        expected = edge_specs.get(edge.relation_type)
        if expected is None:
            invalid_count += 1
            continue
        source_type, target_type = expected
        actual_source = node_types.get(edge.source_node_id)
        actual_target = node_types.get(edge.target_node_id)
        if source_type and actual_source != source_type:
            invalid_count += 1
            continue
        if target_type and actual_target != target_type:
            invalid_count += 1
    return invalid_count


if __name__ == "__main__":
    main()
