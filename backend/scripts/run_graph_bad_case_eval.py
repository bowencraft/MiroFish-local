from __future__ import annotations

import json

from app.services.chinese_ie.quality_reports import run_fixture_suite


def main():
    report = run_fixture_suite()
    for summary in report["summaries"]:
        fixture_name = summary.pop("fixture")
        print(f"{fixture_name}: {json.dumps(summary, ensure_ascii=False)}")
    print("PASS" if report["passes"] else "FAIL")


if __name__ == "__main__":
    main()
