from app.services.chinese_ie.pipeline import ChineseIEPipeline
from app.services.chinese_ie.normalizers import QwenChineseNormalizer
from app.services.chinese_ie.batch_normalizers import BatchQwenChineseNormalizer
from app.services.graph_product.models import GraphBuildRequest


class _CandidateExtractor:
    def extract(self, text, ontology):
        assert text == "梅达多继承了家族头衔。"
        assert ontology == {"entity_types": [], "edge_types": []}
        return {"entities": [{"name": "梅达多"}], "relations": [], "events": [], "relation_candidates": []}


class _Normalizer:
    def normalize(self, candidates, ontology):
        assert candidates == {"entities": [{"name": "梅达多"}], "relations": [], "events": [], "relation_candidates": []}
        assert ontology == {"entity_types": [], "edge_types": []}
        return {"entities": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person"}], "relations": [], "events": []}


def test_pipeline_runs_candidate_then_normalization():
    pipeline = ChineseIEPipeline(
        candidate_extractor=_CandidateExtractor(),
        normalizer=_Normalizer(),
    )
    request = GraphBuildRequest(
        graph_id="graph_demo",
        graph_name="Demo Graph",
        text="梅达多继承了家族头衔。",
        ontology={"entity_types": [], "edge_types": []},
        chunk_size=3000,
        chunk_overlap=200,
    )

    graph_document = pipeline.build_graph_document(request)

    assert graph_document["nodes"][0].node_id == "person:medardo"


class _FakeLLMClient:
    def complete_json(self, prompt):
        assert "Candidates" in prompt
        return {
            "entities": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person", "aliases": ["梅达多子爵"]}],
            "relations": [
                {
                    "source": "person:medardo",
                    "target": "title:viscount",
                    "relation_type": "INHERITS",
                    "fact": "梅达多继承了家族头衔。",
                    "evidence_text": "梅达多继承了家族头衔。",
                }
            ],
        }


def test_qwen_normalizer_merges_aliases_and_keeps_schema_fields():
    normalizer = QwenChineseNormalizer(llm_client=_FakeLLMClient())
    normalized = normalizer.normalize(
        {"entities": [{"name": "梅达多"}, {"name": "梅达多子爵"}], "relations": []},
        {"entity_types": [{"name": "person"}], "edge_types": [{"name": "INHERITS"}]},
    )

    assert normalized["entities"][0]["id"] == "person:medardo"
    assert normalized["relations"][0]["relation_type"] == "INHERITS"


class _FakeBatchLLMClient:
    def complete_json(self, prompt):
        assert "Document-level normalization" in prompt
        return {
            "entities": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person", "aliases": ["梅达多子爵"]}],
            "relations": [{"source": "person:medardo", "target": "title:viscount", "relation_type": "INHERITS", "fact": "梅达多继承头衔", "evidence_text": "梅达多继承了家族头衔。"}],
            "events": [{"id": "event:inheritance", "name": "继承头衔", "entity_type": "event", "evidence_text": "梅达多继承了家族头衔。"}],
        }


def test_batch_normalizer_merges_aliases_across_chunks():
    normalizer = BatchQwenChineseNormalizer(llm_client=_FakeBatchLLMClient())
    normalized = normalizer.normalize(
        {"entities": [{"name": "梅达多"}, {"name": "梅达多子爵"}], "relations": [], "events": []},
        {"entity_types": [{"name": "person"}], "edge_types": [{"name": "INHERITS"}]},
    )

    assert normalized["entities"][0]["aliases"] == ["梅达多子爵"]
