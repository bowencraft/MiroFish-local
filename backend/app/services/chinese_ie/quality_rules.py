from __future__ import annotations

import re


def _is_noisy_name(value: str) -> bool:
    stripped = value.strip()
    if len(stripped) < 2:
        return True
    if len(stripped) > 24:
        return True
    if "http" in stripped.lower() or "/" in stripped or "[" in stripped or "]" in stripped:
        return True
    if re.search(r"\d", stripped):
        return True
    if re.fullmatch(r"[A-Za-z]{1,4}", stripped):
        return True
    if stripped.endswith(("超", "成", "群")) and len(stripped) <= 4:
        return True
    if any(token in stripped for token in ("共同", "依靠", "巨大虚无", "回归医者身份")):
        return True
    if any(token in stripped for token in ("剧情", "叙事", "象征", "影响", "作用", "分析", "报告", "章节")):
        return True
    return False


def filter_noisy_entities(entities: list[dict]) -> list[dict]:
    cleaned = []
    for entity in entities:
        name = str(entity.get("name", "")).strip()
        entity_type = entity.get("entity_type", "entity")
        if entity_type in {"person", "event", "place"} and _is_noisy_name(name):
            continue
        aliases = [alias for alias in entity.get("aliases", []) or [] if not _is_noisy_name(str(alias))]
        entity = dict(entity)
        entity["aliases"] = aliases
        cleaned.append(entity)
    return cleaned
