from __future__ import annotations

import json
import sys
from dataclasses import asdict, is_dataclass
from pathlib import Path

from app.graph_store.factory import create_graph_store
from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.services.graph_ingestion_service import GraphIngestionService
from app.services.graph_query_service import GraphQueryService
from app.services.graphiti_runtime.isolated_state_store import GraphitiIsolatedStateStore


def _to_jsonable(value):
    if is_dataclass(value):
        return asdict(value)
    return value


def handle(payload: dict) -> dict:
    graph_store = create_graph_store()
    action = payload["action"]
    state_store = GraphitiIsolatedStateStore(_resolve_state_file(payload.get("runtime") or {}))

    if action == "persist_graph_document":
        graph_document = payload["graph_document"]
        documents = graph_document.get("documents", [])
        if documents:
            graph_document = {
                "documents": [_deserialize_document(document) for document in documents]
            }
        result = GraphIngestionService(graph_store=graph_store).persist_graph_document(
            graph_id=payload["graph_id"],
            graph_name=payload["graph_name"],
            graph_document=graph_document,
            ontology=payload["ontology"],
        )
        snapshot = graph_store.get_graph_snapshot(payload["graph_id"]).to_dict()
        state_store.write_snapshot(payload["graph_id"], snapshot)
        return _to_jsonable(result)

    snapshot = state_store.read_snapshot(payload["graph_id"])
    if snapshot is not None:
        graph_store.replace_graph(payload["graph_id"], [_snapshot_to_document(snapshot)])
    query_service = GraphQueryService(graph_store=graph_store)
    if action == "get_graph_statistics":
        return query_service.get_graph_statistics(payload["graph_id"])
    if action == "search_graph":
        return query_service.search_graph(
            graph_id=payload["graph_id"],
            query=payload["query"],
            limit=payload.get("limit", 10),
            scope=payload.get("scope", "edges"),
        )
    raise ValueError(f"Unsupported action: {action}")


def _deserialize_document(document: dict) -> GraphDocument:
    return GraphDocument(
        graph_id=document["graph_id"],
        chunk_id=document["chunk_id"],
        text=document.get("text", ""),
        entities=[
            GraphEntity(
                node_id=entity["node_id"],
                name=entity["name"],
                entity_type=entity["entity_type"],
                aliases=list(entity.get("aliases", [])),
            )
            for entity in document.get("entities", [])
        ],
        relations=[
            GraphRelation(
                edge_id=relation["edge_id"],
                source_node_id=relation["source_node_id"],
                target_node_id=relation["target_node_id"],
                relation_type=relation["relation_type"],
                fact=relation.get("fact", ""),
                evidence_text=relation.get("evidence_text", relation.get("fact", "")),
            )
            for relation in document.get("relations", [])
        ],
    )


def _snapshot_to_document(snapshot: dict) -> GraphDocument:
    return GraphDocument(
        graph_id=snapshot["graph_id"],
        chunk_id=f"{snapshot['graph_id']}_isolated_snapshot",
        text="",
        entities=[
            GraphEntity(
                node_id=node["node_id"],
                name=node["name"],
                entity_type=node["entity_type"],
                aliases=list(node.get("aliases", [])),
            )
            for node in snapshot.get("nodes", [])
        ],
        relations=[
            GraphRelation(
                edge_id=edge["edge_id"],
                source_node_id=edge["source_node_id"],
                target_node_id=edge["target_node_id"],
                relation_type=edge["relation_type"],
                fact=edge.get("fact", ""),
                evidence_text=edge.get("evidence_text", edge.get("fact", "")),
            )
            for edge in snapshot.get("edges", [])
        ],
    )


def _resolve_state_file(runtime: dict) -> Path:
    configured = runtime.get("state_file")
    if configured:
        return Path(configured)
    return Path(__file__).with_name(".graphiti_isolated_state.json")


def main() -> None:
    payload = json.loads(sys.stdin.read())
    print(json.dumps(handle(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
