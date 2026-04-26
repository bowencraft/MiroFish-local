from app.services.chinese_ie.profiles import resolve_extraction_profile


def test_profile_detection_prefers_fiction_for_literary_analysis_text():
    profile = resolve_extraction_profile(
        "伊塔洛·卡尔维诺在小说《分成两半的子爵》中描写了梅达多子爵、帕梅拉与特雷洛尼医生的关系。"
    )

    assert profile.name == "fiction_literary"


def test_explicit_profile_overrides_detection():
    profile = resolve_extraction_profile(
        "某个新闻分析文本",
        explicit_profile="generic",
    )

    assert profile.name == "generic"
