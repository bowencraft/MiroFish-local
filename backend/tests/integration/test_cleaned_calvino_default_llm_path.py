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


def test_cleaned_calvino_default_path_uses_structured_llm_when_enabled(monkeypatch):
    monkeypatch.setenv("GRAPH_IE_PROFILE", "fiction_literary")
    monkeypatch.setenv("GRAPH_ALLOW_LLM_IN_TESTS", "1")
    monkeypatch.setenv("GRAPH_LLM_API_KEY", "test-key")
    monkeypatch.setenv("GRAPH_QWEN_STRUCTURED_EXTRACTION_ENABLED", "1")
    monkeypatch.setenv("GRAPH_QWEN_NORMALIZER_ENABLED", "0")
    monkeypatch.setenv("GRAPH_QWEN_SCHEMA_JUDGE_ENABLED", "0")
    monkeypatch.setenv("GRAPH_QWEN_RELATION_ENHANCEMENT_ENABLED", "0")

    class _FakeLLMClient:
        def complete_json(self, prompt):
            assert "structured candidates" in prompt.lower()
            return {
                "entities": [
                    {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
                    {"id": "person:pamela", "name": "帕梅拉", "entity_type": "person", "aliases": []},
                    {"id": "person:sebastiana", "name": "塞芭斯蒂雅娜", "entity_type": "person", "aliases": []},
                ],
                "events": [],
                "relation_candidates": [
                    {
                        "source": "person:medardo",
                        "target": "person:pamela",
                        "source_name": "梅达多子爵",
                        "target_name": "帕梅拉",
                        "relation_type": "LOVES",
                        "evidence_text": "梅达多子爵爱上帕梅拉。",
                    },
                    {
                        "source": "person:medardo",
                        "target": "person:sebastiana",
                        "source_name": "梅达多子爵",
                        "target_name": "塞芭斯蒂雅娜",
                        "relation_type": "EXILES",
                        "evidence_text": "梅达多子爵驱逐塞芭斯蒂雅娜。",
                    },
                ],
            }

    monkeypatch.setattr("app.services.graph_product.build_product.LLMClient", lambda *args, **kwargs: _FakeLLMClient())

    repo_root = Path(__file__).resolve().parents[3]
    text = (repo_root / "logs" / "2026-04-25_llm_cleaned_extracted_text.txt").read_text(encoding="utf-8")
    ontology = json.loads(
        (repo_root / "backend" / "tests" / "fixtures" / "graph_bad_cases" / "calvino_medardo_report" / "input.json").read_text(
            encoding="utf-8"
        )
    )["ontology"]
    ontology["edge_types"].extend(
        [
            {"name": "LOVES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "EXILES", "source_entity_type": "person", "target_entity_type": "person"},
        ]
    )

    product = create_graph_build_product(graph_store=_MemoryGraphStore())
    result = product.build(
        GraphBuildRequest(
            graph_id="graph_cleaned_calvino_llm_default",
            graph_name="Cleaned Calvino Default LLM Path",
            text=text,
            ontology=ontology,
            chunk_size=3000,
            chunk_overlap=200,
        )
    )

    relation_types = {edge.relation_type for edge in result.edges}

    assert {"LOVES", "EXILES"} <= relation_types
