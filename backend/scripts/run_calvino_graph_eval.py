from __future__ import annotations

import json

from app.services.chinese_ie.quality_reports import run_calvino_eval


def main() -> None:
    print(json.dumps(run_calvino_eval(), ensure_ascii=False))


if __name__ == "__main__":
    main()
