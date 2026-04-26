from __future__ import annotations

from collections import OrderedDict

_ROLE_SUFFIXES = ("子爵", "伯爵", "侯爵", "公爵", "大人", "先生", "女士", "医生")


def _canonical_key(name: str) -> str:
    normalized = name.strip().replace(" ", "")
    for suffix in _ROLE_SUFFIXES:
        normalized = normalized.removesuffix(suffix)
    return normalized


def canonicalize_entities(entities: list[dict]) -> list[dict]:
    grouped: OrderedDict[str, dict] = OrderedDict()
    for entity in entities:
        raw_name = str(entity.get("name", "")).strip()
        if not raw_name:
            continue
        canonical_name = _canonical_key(raw_name)
        if not canonical_name:
            continue
        if canonical_name not in grouped:
            grouped[canonical_name] = {
                "id": entity.get("id") or f"{entity.get('entity_type', 'entity')}:{canonical_name}",
                "name": canonical_name,
                "entity_type": entity.get("entity_type", "entity"),
                "aliases": [],
            }
        alias_bucket = grouped[canonical_name]["aliases"]
        for alias in [raw_name, *list(entity.get("aliases", []))]:
            cleaned_alias = str(alias).strip()
            if cleaned_alias and cleaned_alias != canonical_name and cleaned_alias not in alias_bucket:
                alias_bucket.append(cleaned_alias)
    return list(grouped.values())
