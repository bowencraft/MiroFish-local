from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class GraphitiIsolatedStateStore:
    """Persist isolated Graphiti bridge snapshots in a small JSON file."""

    def __init__(self, state_file: str | Path):
        self._state_file = Path(state_file)

    def read_all(self) -> dict[str, Any]:
        if not self._state_file.exists():
            return {}
        content = self._state_file.read_text(encoding="utf-8").strip()
        if not content:
            return {}
        return json.loads(content)

    def write_all(self, payload: dict[str, Any]) -> None:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        self._state_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def read_snapshot(self, graph_id: str) -> dict[str, Any] | None:
        return self.read_all().get(graph_id)

    def write_snapshot(self, graph_id: str, snapshot: dict[str, Any]) -> None:
        state = self.read_all()
        state[graph_id] = snapshot
        self.write_all(state)
