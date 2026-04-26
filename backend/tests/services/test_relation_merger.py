from app.services.chinese_ie.alias_resolution import resolve_entity_aliases
from app.services.chinese_ie.profiles import resolve_extraction_profile
from app.services.chinese_ie.relation_merger import merge_candidate_payloads


def test_alias_resolution_merges_titled_and_untitled_name_variants():
    profile = resolve_extraction_profile("梅达多子爵回到泰拉尔巴。", explicit_profile="fiction_literary")

    entities = resolve_entity_aliases(
        [
            {"id": "person:medardo", "name": "梅达多", "entity_type": "person", "aliases": []},
            {"id": "person:medardo_viscount", "name": "梅达多子爵", "entity_type": "person", "aliases": []},
        ],
        profile=profile,
    )

    assert len(entities) == 1
    assert entities[0]["name"] == "梅达多子爵"
    assert "梅达多" in entities[0]["aliases"]


def test_relation_merger_prefers_explicit_relation_over_related_to():
    profile = resolve_extraction_profile("梅达多子爵爱上帕梅拉。", explicit_profile="fiction_literary")
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}],
        "edge_types": [
            {"name": "LOVES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
        ],
    }
    local_payload = {
        "entities": [
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
            {"id": "person:pamela", "name": "帕梅拉", "entity_type": "person", "aliases": []},
        ],
        "events": [],
        "relation_candidates": [
            {
                "source": "person:medardo",
                "target": "person:pamela",
                "source_name": "梅达多子爵",
                "target_name": "帕梅拉",
                "relation_type": "RELATED_TO",
                "evidence_text": "梅达多子爵爱上帕梅拉。",
            }
        ],
    }
    llm_payload = {
        "entities": [],
        "events": [],
        "relation_candidates": [
            {
                "source": "person:medardo",
                "target": "person:pamela",
                "source_name": "梅达多子爵",
                "target_name": "帕梅拉",
                "relation_type": "LOVES",
                "evidence_text": "梅达多子爵爱上帕梅拉。",
            }
        ],
    }

    merged = merge_candidate_payloads(local_payload, llm_payload, ontology=ontology, profile=profile)

    assert [candidate["relation_type"] for candidate in merged["relation_candidates"]] == ["LOVES"]
