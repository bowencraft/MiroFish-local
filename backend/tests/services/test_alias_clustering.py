from app.services.chinese_ie.alias_resolution import resolve_entity_aliases
from app.services.chinese_ie.profiles import resolve_extraction_profile


def test_alias_clustering_merges_near_duplicate_literary_person_names():
    profile = resolve_extraction_profile("特雷洛尼医生回归。", explicit_profile="fiction_literary")
    entities = resolve_entity_aliases(
        [
            {"id": "person:trelawney", "name": "特雷洛尼医生", "entity_type": "person", "aliases": []},
            {"id": "person:trelawney_short", "name": "雷洛尼医生", "entity_type": "person", "aliases": []},
            {"id": "person:medardo_good", "name": "善的梅达多", "entity_type": "person", "aliases": []},
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
        ],
        profile=profile,
    )

    names = {item["name"] for item in entities}
    assert "特雷洛尼医生" in names
    assert "雷洛尼医生" not in names
    assert "梅达多子爵" in names


def test_alias_clustering_drops_short_suffix_fragments():
    profile = resolve_extraction_profile("塞芭斯蒂雅娜帮助帕梅拉。", explicit_profile="fiction_literary")
    entities = resolve_entity_aliases(
        [
            {"id": "person:sebastiana", "name": "塞芭斯蒂雅娜", "entity_type": "person", "aliases": []},
            {"id": "person:yana", "name": "雅娜", "entity_type": "person", "aliases": []},
        ],
        profile=profile,
    )

    names = {item["name"] for item in entities}
    assert "塞芭斯蒂雅娜" in names
    assert "雅娜" not in names
