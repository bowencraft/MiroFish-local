from __future__ import annotations

import json
from dataclasses import replace

from app.config import Config
from app.services.memory_runtime import LANGMEM_AVAILABLE, build_memory_runtime


def run_memory_runtime_smoke() -> dict[str, object]:
    settings = replace(
        Config.get_graph_stack_settings(),
        memory_scaffold_enabled=True,
    )
    runtime = build_memory_runtime(settings)
    saved = runtime.save(
        graph_id="graph_memory_smoke",
        payload={
            "checkpoint": "smoke-checkpoint",
            "metadata": {"source": "memory_runtime_smoke"},
        },
    )
    loaded = runtime.load("graph_memory_smoke")
    payload = runtime.get_payload("graph_memory_smoke") if hasattr(runtime, "get_payload") else None
    results = runtime.search("graph_memory_smoke", limit=5) if hasattr(runtime, "search") else []
    return {
        "graph_id": "graph_memory_smoke",
        "checkpoint_id": loaded.checkpoint_id,
        "saved_checkpoint_id": saved.checkpoint_id,
        "backend": getattr(getattr(runtime, "_memory_store", None), "backend", "scaffold"),
        "langmem_available": LANGMEM_AVAILABLE,
        "result_count": len(results),
        "payload_checkpoint": payload.get("checkpoint") if payload else None,
    }


def main() -> None:
    print(json.dumps(run_memory_runtime_smoke(), ensure_ascii=False))


if __name__ == "__main__":
    main()
