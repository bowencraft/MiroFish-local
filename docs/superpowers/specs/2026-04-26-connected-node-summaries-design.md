# Connected Nodes And Updating Summaries Design

## Goal

Improve MiroFish graph usability by ensuring graph build and simulation-memory updates do not leave isolated nodes, while adding node summaries that reflect each node's current evidence and relationships.

This design explicitly means **every node should participate in at least one edge**. It does not mean creating a fully connected graph where every node connects to every other node.

## Scope

- Add a graph enrichment stage after extraction/normalization and before persistence.
- Add `summary` and `attributes` support to local graph entities and API snapshots.
- Generate deterministic local summaries for all node types.
- Update summaries when new simulation memory edges are appended.
- Keep the existing HTTP graph read shape compatible with the frontend.

Out of scope:

- Replacing the extractor model.
- Creating all-pairs graph edges.
- Requiring LLM calls for summary generation.

## Architecture

Add a backend service tentatively named `GraphEnrichmentService`.

Inputs:

- `GraphDocument` objects with extracted entities and relations.
- Source document text and relation evidence already present on edges.

Outputs:

- The same graph documents, with added connectivity edges for isolated nodes.
- Entities carrying `summary` and `attributes`.

The enrichment service should be called from `GraphIngestionService.persist_graph_document()` before `graph_store.replace_graph()`. This central placement covers normal graph builds, local recovery rebuilds, and compatibility document ingestion.

## Connectivity Policy

The enrichment service computes node degree from current edges. For every node with degree `0`, it adds one edge using a deterministic policy:

- `role`, `title`, and `artifact` nodes connect to the most central person, using `ASSOCIATED_WITH`.
- `place` nodes connect to the most central event if available, otherwise the most central person, using `LOCATED_IN` or `ASSOCIATED_WITH`.
- `time` nodes connect to the most central event if available, otherwise the most central person, using `OCCURS_AT` or `ASSOCIATED_WITH`.
- `concept` nodes connect to the most central person or event, using `SYMBOLIZES`.
- `event` nodes connect to the most central person, using `PARTICIPATES_IN`.
- Any remaining node type connects to the highest-degree node, using `ASSOCIATED_WITH`.

The enrichment edge fact should be transparent, for example: `自动连接孤立节点：{source} 与 {target} 在文档中相关。` It should not pretend to be directly extracted evidence.

## Summary Policy

Every node receives a `summary` string.

Initial summary inputs:

- Node name, entity type, aliases.
- Adjacent relation types and neighbor names.
- Existing edge evidence snippets.

Default style:

- Person summaries describe identity and known relationships.
- Place summaries describe the location and connected events/characters.
- Event summaries describe participating entities.
- Concept summaries describe connected narrative themes.
- Other nodes receive a concise role/type-based summary.

Simulation-memory updates should preserve existing summaries and recompute summaries for affected source/target nodes after new activity edges are appended.

## Data Model

Extend `GraphEntity` with:

- `summary: str = ""`
- `attributes: dict[str, Any] = field(default_factory=dict)`

Extend `GraphSnapshot.to_dict()` node output with:

- `summary`
- `attributes`

Existing fields `uuid`, `node_id`, `name`, `entity_type`, `labels`, and `aliases` remain unchanged.

## Error Handling

The enrichment stage must be non-blocking:

- If enrichment fails, graph persistence should still continue with the original graph.
- Failures should be logged with graph id and document count.
- Summary generation should never require network calls.

## Testing

Backend tests should cover:

- A graph with isolated role/place/concept nodes becomes fully non-isolated.
- Connectivity edges are added only for isolated nodes.
- Summaries are present in snapshot API output.
- Existing non-isolated nodes keep their extracted relation edges.
- Simulation memory updates preserve and refresh summaries for affected nodes.

Manual browser acceptance:

- Reload `http://localhost:3000/process/proj_16138f2e65c2`.
- The graph should show no isolated visible nodes after rebuild.
- Clicking a node should show a non-empty `Summary`.
