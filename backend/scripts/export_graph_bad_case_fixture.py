from __future__ import annotations

import json
from pathlib import Path


def main():
    fixture_root = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "graph_bad_cases" / "medardo_inheritance"
    fixture_root.mkdir(parents=True, exist_ok=True)

    input_payload = {
        "project_id": "medardo_inheritance",
        "graph_name": "Medardo Inheritance",
        "text": "梅达多继承了泰拉尔巴家族的头衔。阿达尔达与梅达多讨论了这次继承。",
        "ontology": {
            "entity_types": [
                {"name": "person", "attributes": []},
                {"name": "title", "attributes": []},
            ],
            "edge_types": [
                {"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"},
                {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
            ],
        },
    }
    expected_quality = {
        "max_duplicate_name_clusters": 0,
        "min_edge_count": 1,
        "require_event_nodes": False,
    }

    (fixture_root / "input.json").write_text(json.dumps(input_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (fixture_root / "expected_quality.json").write_text(json.dumps(expected_quality, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
