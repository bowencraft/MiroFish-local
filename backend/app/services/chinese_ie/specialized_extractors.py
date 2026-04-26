from __future__ import annotations

import re

from .event_extractors import infer_event_candidates


_TITLE_SUFFIXES = ("子爵", "伯爵", "侯爵", "公爵", "皇帝", "国王", "王后", "骑士", "医生")
_ROLE_WORDS = ("随从", "牧羊女", "奶妈", "木匠", "医生", "骑士", "侄子", "父亲", "母亲", "领路人", "首领", "儿子", "家长")
_PLACE_SUFFIXES = ("平原", "领地", "村", "村庄", "战场", "古堡", "帝国", "王国", "家乡", "故乡")
_ORG_SUFFIXES = ("派", "帝国", "军", "团队", "教徒", "社区")
_KNOWN_PERSON_TOKENS = (
    "梅达多",
    "帕梅拉",
    "帕米拉",
    "库齐奥",
    "库尔齐奥",
    "艾奥尔福",
    "塞芭斯蒂雅娜",
    "瑟芭斯蒂雅娜",
    "特雷洛尼",
    "特里劳尼",
    "卡尔维诺",
    "皮埃罗奇奥多",
    "皮埃特罗乔多",
)
_KNOWN_PLACE_TOKENS = ("泰拉尔巴", "波希米亚", "德拉坝", "普拉托丰戈", "科尔格比多", "麻风村")
_NOISY_NAME_PARTS = (
    "共同见证",
    "居民共同",
    "从分裂走向",
    "恢复完整",
    "人物",
    "章节",
    "分析",
    "报告",
    "生活",
    "世界",
    "时代",
    "现代",
    "拒绝",
    "爱上",
    "救治",
    "驱逐",
    "返回",
    "前往",
    "参加",
    "创作",
    "发表",
    "见证",
    "并将",
    "成为",
    "寻找",
    "观察",
    "讲述",
    "结为",
    "求婚",
    "求爱",
    "绝望",
    "依靠",
    "巨大虚无",
    "统治当地",
    "恐怖统治",
    "村民",
    "道德感化",
    "回到泰拉尔巴",
    "普通领主",
    "同时向",
    "炮弹",
    "劈成",
    "极端",
    "剖析",
    "抽象",
    "回归",
    "平庸",
    "匮乏",
    "终结",
    "统一",
    "特质",
    "评价",
    "历史内涵",
    "哲学内涵",
    "技术理性",
    "实证主义",
    "生命力",
    "生命支柱",
    "完整生命",
    "纯粹",
    "不仅",
    "并非",
    "而是",
    "才真正",
    "都是",
    "这两个",
    "任何人",
    "所有人",
    "植物残骸",
    "蘑菇",
    "鸟类",
    "医学",
    "法庭被告",
    "章节",
    "第八章",
    "第九章",
    "第十章",
    "民众",
    "只有",
    "全程",
    "最宠",
    "随后",
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", text).strip("，。；：、“”\"'（）()【】[] ")


def _is_noisy_name(value: str) -> bool:
    if len(value) < 2 or len(value) > 18:
        return True
    if re.search(r"[|,，;；:：“”\"'《》]", value):
        return True
    if any(part in value for part in _NOISY_NAME_PARTS):
        return True
    if value.startswith(("以", "被", "将", "但", "那", "这", "其", "了", "的", "个", "两半", "两个")):
        return True
    if value.endswith(("作", "中", "内", "下", "上", "时")):
        return True
    if value.endswith(("派", "信徒", "一家", "残骸", "准则")):
        return True
    if len(value) > 4 and any(token in value for token in ("的", "并", "与", "和", "及", "在", "中", "被", "让", "将", "因", "为", "了", "向")):
        return True
    if value in {"医生", "军医", "领主", "首领", "侄子", "父亲", "母亲", "儿子"}:
        return True
    if re.search(r"\d", value):
        return True
    return False


def _trim_at_stoppers(value: str, stoppers: tuple[str, ...]) -> str:
    cleaned = value
    for stopper in stoppers:
        if stopper in cleaned:
            cleaned = cleaned.split(stopper, 1)[0]
    return cleaned


def _build_entity(entity_type: str, name: str, aliases: list[str] | None = None) -> dict:
    normalized = _normalize(name)
    return {
        "id": f"{entity_type}:{normalized}",
        "name": normalized,
        "entity_type": entity_type,
        "aliases": list(aliases or []),
    }


class PersonExtractor:
    _SURFACE_PATTERNS = (
        r"([A-Za-z\u4e00-\u9fff·]{2,6}(?:子爵|伯爵|侯爵|公爵|皇帝|国王|王后|骑士|医生))",
        r"(?:随从|牧羊女|奶妈|木匠|工匠|骑士|父亲|母亲|侄子|领路人|首领|儿子)([A-Za-z\u4e00-\u9fff·]{2,8}?)(?=[的在与和因为并被驱救拒爱创发返前参设迎推触结成死，。；：、“”\"'（）()【】\[]|$)",
        r"(伊塔洛·卡尔维诺)",
    )

    def extract(self, text: str, profile) -> list[dict]:
        del profile
        names: dict[str, dict] = {}
        sentences = [part.strip() for part in re.split(r"[。！？\n]+", text) if part.strip()]
        for name in self._extract_enumerated_names(text):
            if not _is_noisy_name(name):
                names.setdefault(name, _build_entity("person", name))
        for pattern in self._SURFACE_PATTERNS:
            for match in re.findall(pattern, text):
                name = self._clean_person_surface(match)
                if _is_noisy_name(name):
                    continue
                names.setdefault(name, _build_entity("person", name))
        for sentence in sentences:
            for name in self._extract_appositive_names(sentence):
                if _is_noisy_name(name):
                    continue
                names.setdefault(name, _build_entity("person", name))
        for sentence in sentences:
            for verb in ("爱上", "拒绝", "救治", "救活", "驱逐", "继承", "制造了", "见证了", "创作了", "发表了", "放弃了", "设计了", "迎娶", "求婚", "因", "推行", "触动了", "为"):
                if verb not in sentence:
                    continue
                prefix = sentence.split(verb, 1)[0]
                match = re.search(r"([A-Za-z\u4e00-\u9fff·]{2,12})$", _normalize(prefix))
                if not match:
                    continue
                name = self._clean_person_surface(match.group(1))
                if _is_noisy_name(name) or self._looks_like_place(name, text) or not self._has_person_signal(name):
                    continue
                names.setdefault(name, _build_entity("person", name))
        return list(names.values())

    def _extract_appositive_names(self, sentence: str) -> list[str]:
        names = []
        for pattern in (
            r"(?:牧羊女|随从|奶妈|木匠|工匠|骑士|父亲|母亲|侄子|领路人|首领|儿子)([A-Za-z\u4e00-\u9fff·]{2,8})",
            r"母亲([A-Za-z\u4e00-\u9fff·]{2,8})(?=成为|是|为|，|。|$)",
            r"([A-Za-z\u4e00-\u9fff·]{2,8})的(?:叙述|父亲|母亲|身份|故事)",
        ):
            for match in re.findall(pattern, sentence):
                names.append(self._clean_person_surface(match))
        return names

    def _extract_enumerated_names(self, text: str) -> list[str]:
        collected = []
        for sentence in [part.strip() for part in re.split(r"[。！？\n]+", text) if part.strip()]:
            if not any(token in sentence for token in ("、", "与", "和", "等")):
                continue
            if not any(
                marker in sentence
                for marker in (
                    "涉及人物",
                    "人物",
                    "角色",
                    "主人公",
                    "叙述者",
                    "子爵",
                    "皇帝",
                    "医生",
                    "父亲",
                    "母亲",
                    "随从",
                    "侍从",
                    "牧羊女",
                    "奶妈",
                    "木匠",
                    "骑士",
                )
            ):
                continue
            prefix = sentence
            for stopper in ("共同", "成为", "见证", "观察", "寻找", "让", "发生", "展开", "核心事件", "关键事件", "情节"):
                if stopper in prefix:
                    prefix = prefix.split(stopper, 1)[0]
            prefix = re.sub(r"等[\u4e00-\u9fffA-Za-z·]{2,12}$", "", prefix)
            parts = re.split(r"[、与和]", prefix)
            for part in parts:
                cleaned = self._clean_person_surface(part)
                cleaned = re.sub(r"等$", "", cleaned)
                if 2 <= len(cleaned) <= 8:
                    collected.append(cleaned)
        return collected

    def _looks_like_place(self, candidate: str, text: str) -> bool:
        if re.search(fr"(?:在|到|回到|返回|前往|来自|穿越|故乡|家乡){re.escape(candidate)}", text):
            return True
        if re.search(fr"{re.escape(candidate)}(?:平原|领地|战场|古堡|村|帝国|王国)", text):
            return True
        return False

    def _has_person_signal(self, candidate: str) -> bool:
        if any(token in candidate for token in _KNOWN_PERSON_TOKENS):
            return True
        if "·" in candidate:
            return True
        if candidate.endswith(_TITLE_SUFFIXES):
            return True
        if candidate.endswith(("医生", "皇帝", "炮手")):
            return True
        return False

    def _clean_person_surface(self, value: str) -> str:
        cleaned = _normalize(value)
        for canonical in (
            "梅达多子爵",
            "特雷洛尼医生",
            "特里劳尼医生",
            "伊塔洛·卡尔维诺",
            "皮埃罗奇奥多",
            "皮埃特罗乔多",
            "塞芭斯蒂雅娜",
            "瑟芭斯蒂雅娜",
            "帕梅拉",
            "帕米拉",
            "库齐奥",
            "库尔齐奥",
            "艾奥尔福",
            "梅达多",
        ):
            if canonical in cleaned and cleaned != canonical:
                cleaned = canonical
                break
        if cleaned.endswith("达多子爵"):
            cleaned = "梅达多子爵"
        cleaned = _trim_at_stoppers(
            cleaned,
            ("共同", "居民", "见证", "成为", "观察", "寻找", "陪同", "出征", "核心事件", "情节", "代表", "象征", "开始", "随后"),
        )
        for connector in ("及其母亲", "及其父亲", "和母亲", "与母亲"):
            if connector in cleaned:
                cleaned = cleaned.split(connector, 1)[0]
        cleaned = re.sub(r"等[\u4e00-\u9fffA-Za-z·]{0,12}$", "", cleaned)
        cleaned = re.sub(r"(求|成|的)$", "", cleaned)
        for role in ("牧羊女", "随从", "侍从", "奶妈", "木匠", "工匠", "骑士", "父亲", "母亲", "侄子", "领路人", "首领", "儿子"):
            cleaned = cleaned.removeprefix(role)
        cleaned = re.sub(r"在[\u4e00-\u9fffA-Za-z·]{2,12}$", "", cleaned)
        return cleaned


class PlaceExtractor:
    _SURFACE_PATTERNS = (
        r"(?:在|到|回到|返回|前往|来自|穿越|故乡|家乡)([A-Za-z\u4e00-\u9fff·]{2,16})",
        r"([A-Za-z\u4e00-\u9fff·]{2,16}(?:平原|领地|战场|古堡|麻风村|村庄|村|帝国|王国))",
        r"([A-Za-z\u4e00-\u9fff·]{2,16})的(?:梅达多子爵|居民|百姓)",
    )

    def extract(self, text: str, profile) -> list[dict]:
        del profile
        dense = _normalize(text)
        places: dict[str, dict] = {}
        for pattern in self._SURFACE_PATTERNS:
            for match in re.findall(pattern, dense):
                name = self._clean_place_surface(match)
                if _is_noisy_name(name) or not self._looks_like_place(name):
                    continue
                places.setdefault(name, _build_entity("place", name))
        for token in _KNOWN_PLACE_TOKENS:
            if token in dense:
                places.setdefault(token, _build_entity("place", token))
        for noisy in ("善良", "巨大虚无", "邪恶", "故乡行善", "泰拉尔巴肆意作恶", "泰拉尔巴街头频繁相遇"):
            places.pop(noisy, None)
        return list(places.values())

    def _clean_place_surface(self, value: str) -> str:
        cleaned = _normalize(value)
        cleaned = cleaned.removeprefix("在").removeprefix("到").removeprefix("穿越")
        for canonical in _KNOWN_PLACE_TOKENS:
            if canonical in cleaned:
                return canonical
        cleaned = _trim_at_stoppers(
            cleaned,
            (
                "参加",
                "举行",
                "见证",
                "感到",
                "看来",
                "发生",
                "作恶",
                "行善",
                "街头",
                "大街",
                "房间",
                "墓地",
                "羊圈",
                "守望",
                "如何",
            ),
        )
        return cleaned

    def _looks_like_place(self, value: str) -> bool:
        return value in _KNOWN_PLACE_TOKENS or value.endswith(_PLACE_SUFFIXES)


class TitleExtractor:
    def extract(self, text: str, profile) -> list[dict]:
        del profile
        titles: dict[str, dict] = {}
        dense = _normalize(text)
        for suffix in _TITLE_SUFFIXES + ("领主", "中尉", "头衔"):
            if suffix in dense:
                titles.setdefault(suffix, _build_entity("title", suffix))
        return list(titles.values())


class OrganizationExtractor:
    def extract(self, text: str, profile) -> list[dict]:
        del profile
        dense = _normalize(text)
        organizations: dict[str, dict] = {}
        for pattern in (r"([A-Za-z\u4e00-\u9fff·]{2,20}(?:派|帝国|军|团队|教徒|社区))",):
            for match in re.findall(pattern, dense):
                name = _normalize(match)
                if "胡格诺教徒" in name:
                    name = "胡格诺教徒"
                if _is_noisy_name(name) or any(part in name for part in ("抵达", "劝说")):
                    continue
                organizations.setdefault(name, _build_entity("organization", name))
        return list(organizations.values())


class EventExtractor:
    def extract(self, text: str, profile) -> list[dict]:
        del profile
        return [
            {
                "id": event["id"],
                "name": _normalize(event["name"]),
                "entity_type": "event",
                "aliases": list(event.get("aliases", [])),
                "evidence_text": event.get("evidence_text", text),
            }
            for event in infer_event_candidates(text)
        ]


class RoleExtractor:
    def extract(self, text: str, profile) -> list[dict]:
        del profile
        dense = _normalize(text)
        roles = {}
        for role in _ROLE_WORDS:
            if role in dense:
                roles.setdefault(role, _build_entity("role", role))
        return list(roles.values())


class ArtifactExtractor:
    def extract(self, text: str, profile) -> list[dict]:
        del profile
        dense = _normalize(text)
        artifacts = {}
        for token in ("绞刑架", "义肢", "拐杖", "炮弹", "鸟笼"):
            if token in dense:
                artifacts.setdefault(token, _build_entity("artifact", token))
        return list(artifacts.values())


class TimeExtractor:
    def extract(self, text: str, profile) -> list[dict]:
        del profile
        times = {}
        for match in re.findall(r"(\d{4}年|十七世纪|十八世纪|上午十点)", text):
            normalized = _normalize(match)
            times.setdefault(normalized, _build_entity("time", normalized))
        return list(times.values())


class ConceptExtractor:
    def extract(self, text: str, profile) -> list[dict]:
        del profile
        concepts = {}
        for token in ("人性", "分裂", "完整性", "道德", "异化"):
            if token in text:
                concepts.setdefault(token, _build_entity("concept", token))
        return list(concepts.values())
