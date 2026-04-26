from app.services.chinese_ie.profiles import resolve_extraction_profile
from app.services.chinese_ie.relation_cleanup import build_clean_payload
from app.services.chinese_ie.relation_merger import merge_candidate_payloads


def test_profile_dynamic_relation_survives_when_not_in_original_ontology():
    profile = resolve_extraction_profile("梅达多子爵向帕梅拉求爱。", explicit_profile="fiction_literary")
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}],
        "edge_types": [{"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"}],
    }
    local_payload = {
        "entities": [
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
            {"id": "person:pamela", "name": "帕梅拉", "entity_type": "person", "aliases": []},
        ],
        "events": [],
        "relation_candidates": [],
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
                "relation_type": "求爱",
                "evidence_text": "梅达多子爵向帕梅拉求爱。",
            }
        ],
    }

    merged = merge_candidate_payloads(local_payload, llm_payload, ontology=ontology, profile=profile)
    cleaned = build_clean_payload("梅达多子爵向帕梅拉求爱。", ontology, merged)

    assert [edge["relation_type"] for edge in cleaned["relations"]] == ["COURTS"]
    assert cleaned["dynamic_edge_types"][0]["name"] == "COURTS"


def test_related_to_is_suppressed_when_specific_relation_exists_for_same_pair():
    profile = resolve_extraction_profile("梅达多子爵爱上帕梅拉。", explicit_profile="fiction_literary")
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}],
        "edge_types": [
            {"name": "LOVES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
        ],
    }
    payload = merge_candidate_payloads(
        {
            "entities": [
                {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": []},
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
                },
                {
                    "source": "person:medardo",
                    "target": "person:pamela",
                    "source_name": "梅达多子爵",
                    "target_name": "帕梅拉",
                    "relation_type": "LOVES",
                    "evidence_text": "梅达多子爵爱上帕梅拉。",
                },
            ],
        },
        None,
        ontology=ontology,
        profile=profile,
    )
    cleaned = build_clean_payload("梅达多子爵爱上帕梅拉。", ontology, payload)

    assert [edge["relation_type"] for edge in cleaned["relations"]] == ["LOVES"]


def test_person_cooccurrence_does_not_create_related_to_without_explicit_candidate():
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}],
        "edge_types": [{"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"}],
    }
    payload = {
        "entities": [
            {"id": "person:pamela", "name": "帕梅拉", "entity_type": "person", "aliases": []},
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": []},
        ],
        "events": [],
        "relation_candidates": [],
    }

    cleaned = build_clean_payload("帕梅拉与梅达多子爵在泰拉尔巴相遇。", ontology, payload)

    assert cleaned["relations"] == []
