from app.services.chinese_ie.profiles import resolve_extraction_profile
from app.services.chinese_ie.specialized_extractors import (
    EventExtractor,
    PersonExtractor,
    PlaceExtractor,
    RoleExtractor,
    TitleExtractor,
)


_TEXT = (
    "梅达多子爵在随从库齐奥的陪同下前往波希米亚参加战争。"
    "特雷洛尼医生在泰拉尔巴救治村民。"
    "牧羊女帕梅拉拒绝梅达多子爵。"
)


def test_specialized_extractors_cover_core_literary_entities():
    profile = resolve_extraction_profile(_TEXT, explicit_profile="fiction_literary")

    people = {entity["name"] for entity in PersonExtractor().extract(_TEXT, profile)}
    places = {entity["name"] for entity in PlaceExtractor().extract(_TEXT, profile)}
    titles = {entity["name"] for entity in TitleExtractor().extract(_TEXT, profile)}
    roles = {entity["name"] for entity in RoleExtractor().extract(_TEXT, profile)}
    events = {entity["name"] for entity in EventExtractor().extract(_TEXT, profile)}

    assert {"梅达多子爵", "库齐奥", "特雷洛尼医生", "帕梅拉"} <= people
    assert {"波希米亚", "泰拉尔巴"} <= places
    assert "子爵" in titles
    assert {"随从", "医生", "牧羊女"} <= roles
    assert "战争" in events
