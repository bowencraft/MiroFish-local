from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from app.config import Config
from app.graph_store.factory import create_graph_store
from app.services.graph_product.build_product import create_graph_build_product
from app.services.graph_product.models import GraphBuildRequest


FIXTURE_ROOT = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "graph_bad_cases"
SMOKE_TEXT = "梅达多继承了泰拉尔巴家族的头衔。阿达尔达反对这次继承，并与梅达多发生争执。家族长老宣布继承仪式开始。"
SMOKE_ONTOLOGY = {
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


def _normalize_name(value: str) -> str:
    normalized = value.strip().lower().replace(" ", "")
    for suffix in ("子爵", "伯爵", "侯爵", "公爵", "大人", "先生", "女士"):
        normalized = normalized.removesuffix(suffix)
    return normalized


def _is_noisy_person_name(value: str) -> bool:
    stripped = value.strip()
    if len(stripped) > 24:
        return True
    if "http" in stripped.lower() or "/" in stripped or "[" in stripped or "]" in stripped:
        return True
    if re.search(r"\d", stripped):
        return True
    if any(token in stripped for token in ("剧情", "叙事", "象征", "影响", "作用", "分析", "报告")):
        return True
    return False


def _build_request(graph_id: str, graph_name: str, text: str, ontology: dict, *, chunk_size: int) -> GraphBuildRequest:
    return GraphBuildRequest(
        graph_id=graph_id,
        graph_name=graph_name,
        text=text,
        ontology=ontology,
        chunk_size=chunk_size,
        chunk_overlap=0,
    )


def _run_request(request: GraphBuildRequest):
    product = create_graph_build_product(graph_store=create_graph_store())
    return product.build(request)


def _summarize_result(case_name: str, result) -> dict[str, object]:
    nodes = [{"name": node.name, "entity_type": node.entity_type} for node in result.nodes]
    edges = [{"relation_type": edge.relation_type, "fact": edge.fact} for edge in result.edges]
    person_names = [node["name"] for node in nodes if node["entity_type"] == "person"]
    event_names = [node["name"] for node in nodes if node["entity_type"] == "event"]
    title_names = [node["name"] for node in nodes if node["entity_type"] == "title"]
    duplicate_name_clusters = sum(
        1 for count in Counter(_normalize_name(name) for name in person_names if name).values() if count > 1
    )
    noisy_person_nodes = sum(1 for name in person_names if _is_noisy_person_name(name))
    relation_types = [edge["relation_type"] for edge in edges if edge["relation_type"]]
    meaningful_edge_count = sum(1 for relation_type in relation_types if relation_type != "RELATED_TO")
    related_to_only_ratio = 0.0
    if relation_types:
        related_to_only_ratio = relation_types.count("RELATED_TO") / len(relation_types)
    invalid_edge_count = _count_invalid_edges(nodes=nodes, edges=edges)
    settings = Config.get_graph_stack_settings()

    return {
        "case": case_name,
        "graph_id": result.graph_id,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "person_node_count": len(person_names),
        "event_node_count": len(event_names),
        "title_node_count": len(title_names),
        "duplicate_name_clusters": duplicate_name_clusters,
        "noisy_person_nodes": noisy_person_nodes,
        "person_names": person_names,
        "event_names": event_names,
        "title_names": title_names,
        "relation_types": relation_types,
        "meaningful_edge_count": meaningful_edge_count,
        "related_to_only_ratio": related_to_only_ratio,
        "invalid_edge_count": invalid_edge_count,
        "llm_enhancement_used": bool(
            settings.llm_api_key
            and (
                settings.qwen_normalizer_enabled
                or settings.qwen_schema_judge_enabled
                or settings.qwen_relation_enhancement_enabled
            )
        ),
    }


def _count_invalid_edges(*, nodes: list[dict[str, str]], edges: list[dict[str, str]]) -> int:
    node_types = {node["name"]: node["entity_type"] for node in nodes}
    invalid_count = 0
    for edge in edges:
        relation_type = edge.get("relation_type")
        if not relation_type:
            invalid_count += 1
            continue
        if relation_type == "INHERITS" and "title" not in node_types.values():
            invalid_count += 1
    return invalid_count


def _build_fixture_report(fixture_name: str) -> dict[str, object]:
    payload = json.loads((FIXTURE_ROOT / fixture_name / "input.json").read_text(encoding="utf-8"))
    request = _build_request(
        graph_id=f"real_case_{fixture_name}",
        graph_name=payload["graph_name"],
        text=payload["text"],
        ontology=payload["ontology"],
        chunk_size=100,
    )
    return _summarize_result(fixture_name, _run_request(request))


def _build_smoke_report() -> dict[str, object]:
    request = _build_request(
        graph_id="real_case_smoke",
        graph_name="Real Project Smoke",
        text=SMOKE_TEXT,
        ontology=SMOKE_ONTOLOGY,
        chunk_size=120,
    )
    return _summarize_result("smoke", _run_request(request))


def build_real_case_output_report() -> dict[str, dict[str, object]]:
    return {
        "calvino": _build_fixture_report("calvino_medardo_report"),
        "smoke": _build_smoke_report(),
    }


def main() -> None:
    print(json.dumps(build_real_case_output_report(), ensure_ascii=False))


if __name__ == "__main__":
    main()
