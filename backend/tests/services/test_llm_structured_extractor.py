from app.services.chinese_ie.llm_extractors import LLMStructuredCandidateExtractor
from app.services.chinese_ie.profiles import resolve_extraction_profile


class _FakeLLMClient:
    def complete_json(self, prompt):
        assert "structured candidates" in prompt.lower()
        assert "controlled relation schema" in prompt.lower()
        assert "COURTS" in prompt
        assert "WITNESSES" in prompt
        return {
            "entities": [
                {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
                {"id": "place:terralba", "name": "泰拉尔巴", "entity_type": "place", "aliases": []},
            ],
            "events": [
                {"id": "event:duel", "name": "决斗", "entity_type": "event", "aliases": []},
            ],
            "relation_candidates": [
                {
                    "source": "person:medardo",
                    "target": "place:terralba",
                    "source_name": "梅达多子爵",
                    "target_name": "泰拉尔巴",
                    "relation_type": "RETURNS_TO",
                    "evidence_text": "梅达多子爵返回泰拉尔巴。",
                }
            ],
        }


def test_llm_structured_extractor_returns_graph_candidates():
    extractor = LLMStructuredCandidateExtractor(llm_client=_FakeLLMClient())
    profile = resolve_extraction_profile("梅达多子爵返回泰拉尔巴。", explicit_profile="fiction_literary")

    payload = extractor.extract(
        text="梅达多子爵返回泰拉尔巴。",
        ontology={"entity_types": [], "edge_types": []},
        profile=profile,
        local_candidates={"entities": [], "events": [], "relation_candidates": []},
    )

    assert payload["entities"][0]["name"] == "梅达多子爵"
    assert payload["relation_candidates"][0]["relation_type"] == "RETURNS_TO"
