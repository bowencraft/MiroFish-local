from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ExtractionProfile:
    name: str
    core_entity_types: tuple[str, ...]
    supporting_entity_types: tuple[str, ...]
    optional_semantic_types: tuple[str, ...]
    relation_keywords: dict[str, tuple[str, ...]] = field(default_factory=dict)


_CORE = ("person", "place", "organization", "title", "event")
_SUPPORTING = ("role", "artifact", "time")
_OPTIONAL = ("concept",)

_PROFILE_MAP = {
    "generic": ExtractionProfile(
        name="generic",
        core_entity_types=_CORE,
        supporting_entity_types=_SUPPORTING,
        optional_semantic_types=_OPTIONAL,
        relation_keywords={
            "INHERITS": ("继承",),
            "LOVES": ("爱上", "恋慕"),
            "COURTS": ("求爱", "追求"),
            "MARRIES": ("结婚", "婚礼"),
            "EXILES": ("驱逐", "流放"),
            "RETURNS_TO": ("返回", "回到"),
            "TREATS": ("救治", "救活", "缝合"),
            "KIN_OF": ("父亲", "母亲", "儿子", "侄子"),
            "WITNESSES": ("见证", "目睹"),
            "OPPOSES": ("反对", "对抗"),
            "RELATED_TO": ("共同", "帮助", "支持"),
            "PARTICIPATES_IN": ("参加", "经历", "展开", "举行", "发生", "前往"),
        },
    ),
    "fiction_literary": ExtractionProfile(
        name="fiction_literary",
        core_entity_types=_CORE,
        supporting_entity_types=_SUPPORTING,
        optional_semantic_types=_OPTIONAL,
        relation_keywords={
            "INHERITS": ("继承", "承袭"),
            "LOVES": ("爱上", "求爱"),
            "COURTS": ("求爱", "追求", "向"),
            "MARRIES": ("婚礼", "结婚", "迎娶", "成婚"),
            "EXILES": ("驱逐", "流放"),
            "RETURNS_TO": ("返回", "回到"),
            "TREATS": ("救治", "救活", "缝合"),
            "KIN_OF": ("父亲", "母亲", "儿子", "侄子"),
            "WITNESSES": ("见证", "目睹"),
            "OPPOSES": ("对抗", "反对", "争夺", "威胁"),
            "SPLIT_FROM": ("分裂", "分成两半"),
            "REUNITES_WITH": ("重新拼接", "恢复完整", "合二为一"),
            "RULES_OVER": ("统治", "管治", "治理"),
            "RELATED_TO": ("陪同", "帮助", "协助"),
            "PARTICIPATES_IN": ("参加", "前往", "返回", "展开", "举行", "决斗", "战争", "婚礼", "缝合", "救活"),
        },
    ),
    "news_analysis": ExtractionProfile(
        name="news_analysis",
        core_entity_types=_CORE,
        supporting_entity_types=_SUPPORTING,
        optional_semantic_types=_OPTIONAL,
        relation_keywords={
            "REPORTS_ON": ("报道", "披露"),
            "RESPONDS_TO": ("回应", "回复"),
            "SUPPORTS": ("支持",),
            "OPPOSES": ("反对",),
            "RELATED_TO": ("与", "和", "联合"),
        },
    ),
}

_FICTION_HINTS = (
    "小说",
    "子爵",
    "牧羊女",
    "叙述者",
    "章节",
    "卡尔维诺",
    "人物",
    "领地",
    "决斗",
)
_NEWS_HINTS = (
    "记者",
    "报道",
    "媒体",
    "发布会",
    "监管",
    "公司",
    "回应",
)


def detect_extraction_profile(text: str) -> ExtractionProfile:
    lowered = text.lower()
    if any(hint in text for hint in _FICTION_HINTS):
        return _PROFILE_MAP["fiction_literary"]
    if any(hint in text for hint in _NEWS_HINTS) or "news" in lowered:
        return _PROFILE_MAP["news_analysis"]
    return _PROFILE_MAP["generic"]


def resolve_extraction_profile(text: str, explicit_profile: str | None = None) -> ExtractionProfile:
    if explicit_profile:
        return _PROFILE_MAP.get(explicit_profile, _PROFILE_MAP["generic"])
    return detect_extraction_profile(text)
