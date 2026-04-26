import json
from pathlib import Path

from app.services.graph_product.build_product import create_graph_build_product
from app.services.graph_product.models import GraphBuildRequest
from app.graph_store.types import GraphSnapshot


class _MemoryGraphStore:
    def __init__(self):
        self._snapshots = {}

    def replace_graph(self, graph_id, documents):
        nodes = []
        edges = []
        for document in documents:
            nodes.extend(document.entities)
            edges.extend(document.relations)
        self._snapshots[graph_id] = GraphSnapshot(graph_id=graph_id, nodes=nodes, edges=edges)

    def get_graph_snapshot(self, graph_id):
        return self._snapshots[graph_id]


def test_cleaned_calvino_input_builds_people_places_titles_and_relations(monkeypatch):
    monkeypatch.setenv("GRAPH_IE_PROFILE", "fiction_literary")
    monkeypatch.setenv("GRAPH_QWEN_NORMALIZER_ENABLED", "0")
    monkeypatch.setenv("GRAPH_QWEN_SCHEMA_JUDGE_ENABLED", "0")
    monkeypatch.setenv("GRAPH_QWEN_RELATION_ENHANCEMENT_ENABLED", "0")

    repo_root = Path(__file__).resolve().parents[3]
    text = (repo_root / "logs" / "2026-04-25_llm_cleaned_extracted_text.txt").read_text(encoding="utf-8")
    ontology = json.loads(
        (repo_root / "backend" / "tests" / "fixtures" / "graph_bad_cases" / "calvino_medardo_report" / "input.json").read_text(
            encoding="utf-8"
        )
    )["ontology"]

    product = create_graph_build_product(graph_store=_MemoryGraphStore())
    result = product.build(
        GraphBuildRequest(
            graph_id="graph_cleaned_calvino_regression",
            graph_name="Cleaned Calvino Regression",
            text=text,
            ontology=ontology,
            chunk_size=3000,
            chunk_overlap=200,
        )
    )

    person_names = {node.name for node in result.nodes if node.entity_type == "person"}
    place_names = {node.name for node in result.nodes if node.entity_type == "place"}
    title_names = {node.name for node in result.nodes if node.entity_type == "title"}
    relation_types = {edge.relation_type for edge in result.edges}

    assert {"梅达多子爵", "帕梅拉", "库齐奥", "特雷洛尼医生", "皮埃特罗乔多", "塞芭斯蒂雅娜", "艾奥尔福"} <= person_names
    assert {"泰拉尔巴", "波希米亚"} <= place_names
    assert "子爵" in title_names
    assert result.edge_count >= 4
    assert relation_types - {"RELATED_TO"}
    assert "雷洛尼医生" not in person_names
    assert "般的依靠" not in person_names
    assert "巨大虚无" not in place_names
