from __future__ import annotations

from ..config import Config
from .neo4j_qdrant_store import Neo4jQdrantGraphStore

_GRAPH_STORE: Neo4jQdrantGraphStore | None = None


def create_graph_store() -> Neo4jQdrantGraphStore:
    global _GRAPH_STORE
    if _GRAPH_STORE is None:
        settings = Config.get_graph_stack_settings()
        _GRAPH_STORE = Neo4jQdrantGraphStore(settings=settings)
    return _GRAPH_STORE
