from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class GraphMemoryState:
    graph_id: str
    checkpoint_id: str | None
    metadata: dict[str, Any] = field(default_factory=dict)
