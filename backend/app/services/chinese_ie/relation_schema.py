from __future__ import annotations


_RELATION_ALIASES = {
    "求爱": "COURTS",
    "追求": "COURTS",
    "想迎娶": "COURTS",
    "结婚": "MARRIES",
    "婚礼": "MARRIES",
    "举行婚礼": "MARRIES",
    "见证": "WITNESSES",
    "目睹": "WITNESSES",
    "对抗": "OPPOSES",
    "反对": "OPPOSES",
    "分裂": "SPLIT_FROM",
    "分成两半": "SPLIT_FROM",
    "重新拼接": "REUNITES_WITH",
    "恢复完整": "REUNITES_WITH",
    "统治": "RULES_OVER",
}

_PROFILE_DYNAMIC_EDGE_TYPES = {
    "generic": {
        "COURTS": ("person", "person"),
        "MARRIES": ("person", "person"),
        "WITNESSES": ("person", "event"),
        "OPPOSES": ("person", "person"),
    },
    "fiction_literary": {
        "COURTS": ("person", "person"),
        "MARRIES": ("person", "person"),
        "WITNESSES": ("person", "event"),
        "OPPOSES": ("person", "person"),
        "SPLIT_FROM": ("person", "person"),
        "REUNITES_WITH": ("person", "person"),
        "RULES_OVER": ("person", "place"),
    },
}


def normalize_relation_type(raw_relation_type: str | None, *, profile) -> str | None:
    if not raw_relation_type:
        return None
    normalized = str(raw_relation_type).strip()
    if not normalized:
        return None
    return _RELATION_ALIASES.get(normalized, normalized.upper() if normalized.isascii() else normalized)


def allowed_relation_names(ontology: dict, *, profile) -> set[str]:
    names = {edge.get("name") for edge in ontology.get("edge_types", []) if edge.get("name")}
    names.update(_PROFILE_DYNAMIC_EDGE_TYPES.get(profile.name, {}))
    return names


def dynamic_edge_type(relation_type: str, ontology: dict, *, profile) -> dict | None:
    existing = {edge.get("name") for edge in ontology.get("edge_types", []) if edge.get("name")}
    if relation_type in existing:
        return None
    spec = _PROFILE_DYNAMIC_EDGE_TYPES.get(profile.name, {}).get(relation_type)
    if spec is None:
        return None
    source_type, target_type = spec
    return {
        "name": relation_type,
        "source_entity_type": source_type,
        "target_entity_type": target_type,
        "source": "profile_dynamic",
        "profile": profile.name,
    }


def dynamic_edge_types_for(relation_types: set[str], ontology: dict, *, profile) -> list[dict]:
    edge_types = []
    for relation_type in sorted(relation_types):
        edge_type = dynamic_edge_type(relation_type, ontology, profile=profile)
        if edge_type is not None:
            edge_types.append(edge_type)
    return edge_types
