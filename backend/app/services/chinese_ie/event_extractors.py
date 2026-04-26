from __future__ import annotations


_EVENT_KEYWORDS = (
    "继承仪式",
    "战争",
    "战斗",
    "决斗",
    "婚礼",
    "手术",
    "出征",
    "火灾",
    "流放",
    "迫害",
    "发布会",
    "发布",
    "仪式",
    "会议",
)


def infer_event_candidates(text: str) -> list[dict]:
    events = []
    seen = set()
    for keyword in _EVENT_KEYWORDS:
        if keyword in text:
            seen.add(keyword)
            events.append(
                {
                    "id": f"event:{keyword}",
                    "name": keyword,
                    "entity_type": "event",
                    "aliases": [],
                    "evidence_text": text,
                }
            )
    event_aliases = {
        "参加对抗土耳其人的战争": "土耳其战争",
        "展开了拼死搏斗": "拼死搏斗",
        "将两半身体重新拼接": "身体拼接",
        "举行婚礼": "婚礼",
    }
    for match, event_name in event_aliases.items():
        if match in text and match not in seen:
            seen.add(event_name)
            events.append(
                {
                    "id": f"event:{event_name}",
                    "name": event_name,
                    "entity_type": "event",
                    "aliases": [match],
                    "evidence_text": text,
                }
            )
    return events


def ensure_event_candidates(payload: dict, text: str) -> list[dict]:
    events = []
    for item in payload.get("events", []) or []:
        events.append(
            {
                "id": item.get("id") or f"event:{item['name']}",
                "name": item["name"],
                "entity_type": item.get("entity_type", "event"),
                "aliases": list(item.get("aliases", [])),
                "evidence_text": item.get("evidence_text", text),
            }
        )
    if not events:
        return infer_event_candidates(text)
    return events
