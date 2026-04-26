from __future__ import annotations

import json
from pathlib import Path

from app.services.graphiti_runtime.pdf_fixture_loader import load_pdf_text


PDF_PATH = Path(
    "/Users/bowenwang/Desktop/mirofish/references/意欲的断裂与整合：伊塔洛·卡尔维诺《分成两半的子爵》深度文学解构报告.pdf"
)
FIXTURE_PATH = Path(
    "/Users/bowenwang/Desktop/mirofish/backend/tests/fixtures/graph_bad_cases/calvino_medardo_report/input.json"
)


def build_calvino_pdf_fixture() -> dict:
    text = load_pdf_text(PDF_PATH)
    return {
        "graph_id": "graph_calvino_medardo_report",
        "graph_name": "Calvino Medardo Report",
        "text": text,
        "ontology": {
            "entity_types": [
                {"name": "person", "attributes": []},
                {"name": "title", "attributes": []},
                {"name": "event", "attributes": []},
                {"name": "place", "attributes": []},
            ],
            "edge_types": [
                {"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"},
                {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
                {"name": "PARTICIPATES_IN", "source_entity_type": "person", "target_entity_type": "event"},
            ],
        },
    }


def write_calvino_pdf_fixture() -> dict:
    payload = build_calvino_pdf_fixture()
    FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    print(json.dumps(write_calvino_pdf_fixture(), ensure_ascii=False))


if __name__ == "__main__":
    main()
