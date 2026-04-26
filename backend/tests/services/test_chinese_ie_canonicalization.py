from app.services.chinese_ie.canonicalization import canonicalize_entities


def test_canonicalize_entities_merges_spaced_name_variants():
    entities = [
        {"id": "person:梅达多", "name": "梅达多", "entity_type": "person", "aliases": []},
        {"id": "person:梅 达 多", "name": "梅 达 多", "entity_type": "person", "aliases": []},
        {"id": "person:梅达多子爵", "name": "梅达多子爵", "entity_type": "person", "aliases": []},
    ]

    canonical = canonicalize_entities(entities)

    assert len(canonical) == 1
    assert canonical[0]["name"] == "梅达多"
