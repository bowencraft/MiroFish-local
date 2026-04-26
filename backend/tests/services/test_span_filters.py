from app.services.chinese_ie.profiles import resolve_extraction_profile
from app.services.chinese_ie.specialized_extractors import PersonExtractor, PlaceExtractor


def test_span_filters_reject_contaminated_analysis_spans():
    text = "库齐奥、塞芭斯蒂雅娜与艾奥尔福等泰拉尔巴居民共同见证了子爵从分裂走向统一的过程。"
    profile = resolve_extraction_profile(text, explicit_profile="fiction_literary")

    people = {item["name"] for item in PersonExtractor().extract(text, profile)}
    places = {item["name"] for item in PlaceExtractor().extract(text, profile)}

    assert "库齐奥" in people
    assert "塞芭斯蒂雅娜" in people
    assert "艾奥尔福" in people
    assert "奥尔福等泰拉尔巴居民共同" not in people
    assert "泰拉尔巴" in places
    assert "从分裂走向统一" not in places


def test_sentence_span_filters_keep_names_from_complex_apposition():
    text = "牧羊女帕梅拉及其母亲塞芭斯蒂雅娜成为梅达多子爵暴政下的受害者。"
    profile = resolve_extraction_profile(text, explicit_profile="fiction_literary")

    people = {item["name"] for item in PersonExtractor().extract(text, profile)}

    assert "帕梅拉" in people
    assert "塞芭斯蒂雅娜" in people
    assert "拉及其母亲塞芭斯蒂雅娜成" not in people
    assert "塞芭斯蒂雅娜成" not in people


def test_span_filters_reject_literary_action_fragments_as_people():
    text = "恶的梅达多制造恐怖统治当地，善的梅达多救治村民并以道德感化帕梅拉。骑士艾奥尔福陪同他出征。梅达多被炮弹劈成善恶两半。"
    profile = resolve_extraction_profile(text, explicit_profile="fiction_literary")

    people = {item["name"] for item in PersonExtractor().extract(text, profile)}

    assert "艾奥尔福" in people
    assert "骑士艾奥尔福" not in people
    assert "制造恐怖统治当地" not in people
    assert "治村民并" not in people
    assert "道德感化" not in people
    assert "炮弹劈成善恶两半" not in people
    assert "以普通领主" not in people


def test_sentence_span_filters_trim_relation_suffix_particles():
    text = "帕梅拉求婚失败后，库齐奥的叙述继续推进。"
    profile = resolve_extraction_profile(text, explicit_profile="fiction_literary")

    people = {item["name"] for item in PersonExtractor().extract(text, profile)}

    assert "帕梅拉" in people
    assert "帕梅拉求" not in people
    assert "库齐奥" in people
    assert "库齐奥的" not in people
