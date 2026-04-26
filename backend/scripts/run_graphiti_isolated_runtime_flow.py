from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from scripts.run_real_project_graph_smoke import run_real_project_graph_flow


@contextmanager
def _temporary_env(updates: dict[str, str]):
    original = {key: os.environ.get(key) for key in updates}
    try:
        for key, value in updates.items():
            os.environ[key] = value
        yield
    finally:
        for key, value in original.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def run_graphiti_isolated_runtime_flow() -> dict:
    helper_script = Path("/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_isolated_bridge.py")
    with NamedTemporaryFile(prefix="mirofish-graphiti-state-", suffix=".json") as tmp_file:
        with _temporary_env(
            {
                "GRAPH_RUNTIME_BACKEND": "graphiti",
                "GRAPHITI_EXECUTION_MODE": "isolated",
                "GRAPHITI_PYTHON_BIN": sys.executable,
                "GRAPHITI_HELPER_SCRIPT": str(helper_script),
                "GRAPHITI_STATE_FILE": tmp_file.name,
            }
        ):
            report = run_real_project_graph_flow()
    report["runtime_backend"] = "graphiti"
    report["bridge_mode"] = "isolated"
    return report
