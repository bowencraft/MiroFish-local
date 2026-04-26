from app.services.chinese_ie.profiles import resolve_extraction_profile
from app.services.chinese_ie.relation_candidates import extract_relation_candidates


def test_fiction_profile_emits_specific_relation_types():
    profile = resolve_extraction_profile(
        "梅达多子爵爱上帕梅拉。梅达多子爵驱逐塞芭斯蒂雅娜。",
        explicit_profile="fiction_literary",
    )
    payload = {
        "entities": [
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
            {"id": "person:pamela", "name": "帕梅拉", "entity_type": "person", "aliases": []},
            {"id": "person:sebastiana", "name": "塞芭斯蒂雅娜", "entity_type": "person", "aliases": []},
        ],
        "events": [],
    }
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}],
        "edge_types": [
            {"name": "LOVES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "EXILES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
        ],
    }

    candidates = extract_relation_candidates(
        "梅达多子爵爱上帕梅拉。梅达多子爵驱逐塞芭斯蒂雅娜。",
        ontology,
        payload,
        profile=profile,
    )

    assert {item["relation_type"] for item in candidates} >= {"LOVES", "EXILES"}


def test_fiction_profile_emits_literary_relation_types():
    profile = resolve_extraction_profile(
        "梅达多子爵向帕梅拉求爱。帕梅拉与梅达多子爵举行婚礼。艾奥尔福见证了决斗。",
        explicit_profile="fiction_literary",
    )
    payload = {
        "entities": [
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
            {"id": "person:pamela", "name": "帕梅拉", "entity_type": "person", "aliases": []},
            {"id": "person:aiolfo", "name": "艾奥尔福", "entity_type": "person", "aliases": []},
        ],
        "events": [
            {"id": "event:duel", "name": "决斗", "entity_type": "event", "aliases": []},
            {"id": "event:wedding", "name": "婚礼", "entity_type": "event", "aliases": []},
        ],
    }
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}, {"name": "event", "attributes": []}],
        "edge_types": [
            {"name": "COURTS", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "MARRIES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "WITNESSES", "source_entity_type": "person", "target_entity_type": "event"},
            {"name": "PARTICIPATES_IN", "source_entity_type": "person", "target_entity_type": "event"},
            {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
        ],
    }

    candidates = extract_relation_candidates(
        "梅达多子爵向帕梅拉求爱。帕梅拉与梅达多子爵举行婚礼。艾奥尔福见证了决斗。",
        ontology,
        payload,
        profile=profile,
    )

    assert {item["relation_type"] for item in candidates} >= {"COURTS", "MARRIES", "WITNESSES"}
