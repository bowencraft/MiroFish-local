"""Run a local PaddleNLP UIE proof-of-concept against a MiroFish project."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app.models.project import ProjectManager
from paddlenlp import Taskflow


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run PaddleNLP UIE PoC for MiroFish text.")
    parser.add_argument("--project-id", required=True, help="MiroFish project id")
    parser.add_argument(
        "--model",
        default="uie-micro",
        help="Taskflow information extraction model name, for example uie-micro or uie-base",
    )
    parser.add_argument(
        "--task-path",
        default="/tmp/mirofish-uie-poc",
        help="Directory used to cache the downloaded model",
    )
    parser.add_argument(
        "--text-limit",
        type=int,
        default=600,
        help="Maximum number of input characters for the PoC run",
    )
    parser.add_argument(
        "--schema",
        default='["人物","组织",{"任职关系":["人物","组织"]},{"创办关系":["人物","组织"]}]',
        help="JSON schema passed to Taskflow",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    project = ProjectManager.get_project(args.project_id)
    if project is None:
        raise SystemExit(f"Project not found: {args.project_id}")

    text = (ProjectManager.get_extracted_text(args.project_id) or "").strip()
    if not text:
        raise SystemExit(f"No extracted text for project: {args.project_id}")

    text = text[: args.text_limit]
    schema = json.loads(args.schema)

    init_start = time.time()
    extractor = Taskflow(
        "information_extraction",
        schema=schema,
        model=args.model,
        task_path=str(Path(args.task_path).expanduser()),
    )
    init_elapsed = time.time() - init_start

    infer_start = time.time()
    result = extractor(text)
    infer_elapsed = time.time() - infer_start

    print(json.dumps(
        {
            "project_id": args.project_id,
            "model": args.model,
            "task_path": args.task_path,
            "text_limit": args.text_limit,
            "init_elapsed_seconds": round(init_elapsed, 2),
            "infer_elapsed_seconds": round(infer_elapsed, 2),
            "text_preview": text,
            "result": result,
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
