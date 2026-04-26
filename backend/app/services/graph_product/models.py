from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class GraphBuildRequest:
    graph_id: str
    graph_name: str
    text: str
    ontology: dict[str, Any]
    chunk_size: int
    chunk_overlap: int
    extraction_profile: str | None = None


@dataclass(frozen=True, slots=True)
class GraphBuildProductResult:
    graph_id: str
    graph_name: str
    node_count: int
    edge_count: int
    chunks_processed: int
    warnings: list[str] = field(default_factory=list)
