from __future__ import annotations

import re
from collections import OrderedDict


_TITLE_SUFFIXES = ("子爵", "伯爵", "侯爵", "公爵", "皇帝", "国王", "王后", "骑士", "医生", "先生", "女士")
_NOISY_PARTS = (
    "共同见证",
    "从分裂走向",
    "恢复完整",
    "推行",
    "举行",
    "展开",
    "发生",
    "世界",
    "报告",
    "回归医者身份",
    "般的依靠",
    "巨大虚无",
)
_FICTION_PREFIXES = ("善的", "恶的", "善良的", "邪恶的", "完整的")


def _normalize_name(name: str) -> str:
    normalized = re.sub(r"\s+", "", name).strip()
    normalized = normalized.strip("，。；：、“”\"'（）()【】[] ")
    return normalized


def _base_person_key(name: str) -> str:
    normalized = _normalize_name(name)
    for prefix in _FICTION_PREFIXES:
        normalized = normalized.removeprefix(prefix)
    for suffix in _TITLE_SUFFIXES:
        normalized = normalized.removesuffix(suffix)
    return normalized


def _cluster_person_key(name: str, existing_keys: list[str], profile_name: str) -> str:
    base = _base_person_key(name)
    if profile_name != "fiction_literary":
        return base
    for current in existing_keys:
        if current == base:
            return current
        if len(base) <= 2 and current.endswith(base):
            return current
        if len(current) <= 2 and base.endswith(current):
            return base
        if current.endswith(base) or base.endswith(current):
            shorter = min(len(current), len(base))
            longer = max(len(current), len(base))
            if longer - shorter <= 2:
                return current if len(current) >= len(base) else base
    return base


def _preferred_name(names: list[str], entity_type: str, profile_name: str) -> str:
    cleaned = [name for name in names if name]
    if not cleaned:
        return ""
    if entity_type == "person" and profile_name == "fiction_literary":
        titled = [name for name in cleaned if name.endswith(_TITLE_SUFFIXES)]
        if titled:
            return max(titled, key=len)
    return max(cleaned, key=len)


def resolve_entity_aliases(entities: list[dict], *, profile) -> list[dict]:
    grouped: OrderedDict[tuple[str, str], dict] = OrderedDict()
    id_mapping: dict[str, str] = {}

    for entity in entities:
        raw_name = _normalize_name(str(entity.get("name", "")))
        if not raw_name:
            continue
        entity_type = str(entity.get("entity_type", "entity")).lower()
        if any(part in raw_name for part in _NOISY_PARTS):
            continue
        if entity_type == "person":
            existing_person_keys = [current_key for current_type, current_key in grouped.keys() if current_type == "person"]
            group_key = _cluster_person_key(raw_name, existing_person_keys, profile.name)
        else:
            group_key = raw_name
        key = (entity_type, group_key)
        bucket = grouped.setdefault(
            key,
            {
                "id": entity.get("id") or f"{entity_type}:{group_key}",
                "entity_type": entity_type,
                "names": [],
                "aliases": [],
            },
        )
        bucket["names"].append(raw_name)
        for alias in [raw_name, *list(entity.get("aliases", []) or [])]:
            cleaned_alias = _normalize_name(str(alias))
            if cleaned_alias and cleaned_alias not in bucket["aliases"]:
                bucket["aliases"].append(cleaned_alias)
        original_id = entity.get("id")
        if original_id:
            id_mapping[original_id] = bucket["id"]

    resolved = []
    for bucket in grouped.values():
        canonical_name = _preferred_name(bucket["names"], bucket["entity_type"], profile.name)
        aliases = [alias for alias in bucket["aliases"] if alias and alias != canonical_name]
        resolved.append(
            {
                "id": bucket["id"],
                "name": canonical_name,
                "entity_type": bucket["entity_type"],
                "aliases": aliases,
            }
        )
        for alias in [canonical_name, *aliases]:
            id_mapping[f"{bucket['entity_type']}:{alias}"] = bucket["id"]

    return resolved


def build_entity_lookup(entities: list[dict]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for entity in entities:
        mapping[str(entity["id"])] = str(entity["id"])
        mapping[_normalize_name(str(entity["name"]))] = str(entity["id"])
        for alias in entity.get("aliases", []) or []:
            mapping[_normalize_name(str(alias))] = str(entity["id"])
    return mapping
