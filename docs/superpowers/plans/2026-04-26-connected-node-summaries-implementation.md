# Connected Node Summaries Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ensure local graph builds and simulation memory updates produce no isolated nodes and expose non-empty, relationship-aware node summaries.

**Architecture:** Add a deterministic backend enrichment stage that runs before graph persistence. Extend `GraphEntity` to carry `summary` and `attributes`, serialize those fields through `GraphSnapshot.to_dict()`, and refresh summaries after simulation memory updates by re-enriching the carried snapshot.

**Tech Stack:** Python dataclasses, pytest, existing local graph store, Vue/D3 detail panel already reading `summary`.

---

## File Structure

- Create `backend/app/services/graph_enrichment_service.py`: graph-level connectivity and summary generation.
- Modify `backend/app/graph_store/types.py`: add `summary` and `attributes` to `GraphEntity` and API serialization.
- Modify `backend/app/services/chinese_ie/document_assembler.py`: preserve candidate summaries/attributes if present.
- Modify `backend/app/services/graph_ingestion_service.py`: call enrichment before `replace_graph()`.
- Modify `backend/app/services/local_graph_memory_updater.py`: re-enrich snapshot after simulation activity documents are appended.
- Add `backend/tests/services/test_graph_enrichment_service.py`: unit coverage for isolated-node connection and summaries.
- Update `backend/tests/services/test_graph_store_types.py`: assert serialized summaries/attributes.
- Update affected tests that instantiate `GraphEntity` only if needed.

---

### Task 1: Add Graph Entity Summary Shape

**Files:**
- Modify: `backend/app/graph_store/types.py`
- Modify: `backend/app/services/chinese_ie/document_assembler.py`
- Test: `backend/tests/services/test_graph_store_types.py`

- [ ] **Step 1: Write the failing serialization test**

Add assertions to `test_graph_snapshot_to_dict_includes_frontend_compatibility_fields`:

```python
assert payload["nodes"][0]["summary"] == "梅达多是泰拉尔巴子爵。"
assert payload["nodes"][0]["attributes"] == {"role": "protagonist"}
```

Update the test entity setup:

```python
GraphEntity(
    node_id="person:medardo",
    name="梅达多",
    entity_type="person",
    aliases=["梅达多子爵"],
    summary="梅达多是泰拉尔巴子爵。",
    attributes={"role": "protagonist"},
)
```

- [ ] **Step 2: Run the test to verify it fails**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_graph_store_types.py -q
```

Expected: FAIL because `GraphEntity` does not accept `summary`/`attributes`.

- [ ] **Step 3: Implement the minimal data shape**

Add to `GraphEntity`:

```python
summary: str = ""
attributes: dict[str, Any] = field(default_factory=dict)
```

Add to `GraphSnapshot.to_dict()` node output:

```python
"summary": node.summary,
"attributes": dict(node.attributes),
```

In `ChineseGraphDocumentAssembler`, pass through:

```python
summary=entity.get("summary", ""),
attributes=dict(entity.get("attributes", {}) or {}),
```

- [ ] **Step 4: Run the test to verify it passes**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_graph_store_types.py -q
```

Expected: PASS.

---

### Task 2: Add Deterministic Enrichment Service

**Files:**
- Create: `backend/app/services/graph_enrichment_service.py`
- Test: `backend/tests/services/test_graph_enrichment_service.py`

- [ ] **Step 1: Write failing enrichment tests**

Create tests for:

```python
def test_enrichment_connects_isolated_nodes_and_adds_summaries():
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多子爵在泰拉尔巴参加战争。分裂象征人性的破裂。",
        entities=[
            GraphEntity(node_id="person:梅达多子爵", name="梅达多子爵", entity_type="person"),
            GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
            GraphEntity(node_id="concept:分裂", name="分裂", entity_type="concept"),
            GraphEntity(node_id="role:子爵", name="子爵", entity_type="role"),
        ],
        relations=[
            GraphRelation(
                edge_id="edge_1",
                source_node_id="person:梅达多子爵",
                target_node_id="event:战争",
                relation_type="PARTICIPATES_IN",
                fact="梅达多子爵参加战争",
                evidence_text="梅达多子爵在泰拉尔巴参加战争。",
            )
        ],
    )

    result = GraphEnrichmentService().enrich_documents("graph_demo", [document])
    nodes = {node.node_id: node for node in result[0].entities}
    edges = result[0].relations
    degree = _degree(nodes.keys(), edges)

    assert all(value > 0 for value in degree.values())
    assert any(edge.relation_type == "SYMBOLIZES" for edge in edges)
    assert any(edge.relation_type == "ASSOCIATED_WITH" for edge in edges)
    assert all(node.summary for node in nodes.values())
```

Add a second test:

```python
def test_enrichment_does_not_duplicate_existing_connected_edges():
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多子爵参加战争。",
        entities=[
            GraphEntity(node_id="person:梅达多子爵", name="梅达多子爵", entity_type="person"),
            GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
        ],
        relations=[
            GraphRelation(
                edge_id="edge_1",
                source_node_id="person:梅达多子爵",
                target_node_id="event:战争",
                relation_type="PARTICIPATES_IN",
                fact="梅达多子爵参加战争",
                evidence_text="梅达多子爵参加战争。",
            )
        ],
    )

    result = GraphEnrichmentService().enrich_documents("graph_demo", [document])
    assert len(result[0].relations) == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_graph_enrichment_service.py -q
```

Expected: FAIL because `GraphEnrichmentService` does not exist.

- [ ] **Step 3: Implement `GraphEnrichmentService`**

Implement:

```python
class GraphEnrichmentService:
    def enrich_documents(self, graph_id: str, documents: list[GraphDocument]) -> list[GraphDocument]:
        ...
```

Required behavior:

- Flatten nodes and edges across documents.
- Compute degree.
- Pick central target by highest degree, preferring `person`, then `event`, then any node.
- Add one deterministic enrichment edge for each degree-zero node.
- Generate summaries for every node from aliases and adjacent edges.
- Preserve original extracted edges and avoid duplicate enrichment edge ids.
- Return one or more `GraphDocument` instances with enriched node objects.

- [ ] **Step 4: Run enrichment tests**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_graph_enrichment_service.py -q
```

Expected: PASS.

---

### Task 3: Wire Enrichment Into Persistence

**Files:**
- Modify: `backend/app/services/graph_ingestion_service.py`
- Test: `backend/tests/services/test_graph_ingestion_service.py`

- [ ] **Step 1: Write failing ingestion test**

Add a test that persists a document with one isolated concept node and asserts snapshot has no isolated nodes and summaries are serialized.

```python
def test_persist_graph_document_enriches_isolated_nodes_and_summaries():
    store = create_graph_store()
    service = GraphIngestionService(graph_store=store)
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多子爵参加战争。分裂是核心主题。",
        entities=[
            GraphEntity(node_id="person:梅达多子爵", name="梅达多子爵", entity_type="person"),
            GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
            GraphEntity(node_id="concept:分裂", name="分裂", entity_type="concept"),
        ],
        relations=[
            GraphRelation(
                edge_id="edge_1",
                source_node_id="person:梅达多子爵",
                target_node_id="event:战争",
                relation_type="PARTICIPATES_IN",
                fact="梅达多子爵参加战争",
                evidence_text="梅达多子爵参加战争。",
            )
        ],
    )

    service.persist_graph_document(
        graph_id="graph_demo",
        graph_name="Demo",
        graph_document={"documents": [document]},
        ontology={},
    )
    snapshot = store.get_graph_snapshot("graph_demo")
    degree = _degree([node.node_id for node in snapshot.nodes], snapshot.edges)

    assert all(value > 0 for value in degree.values())
    assert all(node.summary for node in snapshot.nodes)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_graph_ingestion_service.py -q
```

Expected: FAIL because ingestion does not enrich isolated nodes.

- [ ] **Step 3: Call enrichment before replace_graph**

In `GraphIngestionService.__init__`, accept optional `enrichment_service`.

Before `replace_graph()`:

```python
documents = self.enrichment_service.enrich_documents(graph_id, documents)
```

Wrap in try/except and log warning, preserving original documents on failure.

- [ ] **Step 4: Run ingestion and graph store tests**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_graph_ingestion_service.py tests/graph_store/test_neo4j_qdrant_store.py -q
```

Expected: PASS.

---

### Task 4: Refresh Summaries During Simulation Memory Updates

**Files:**
- Modify: `backend/app/services/local_graph_memory_updater.py`
- Test: `backend/tests/services/test_local_graph_memory_updater.py`

- [ ] **Step 1: Write failing memory update test**

Add a test where an existing person has a summary, a new activity edge is appended, and the resulting snapshot keeps non-empty summaries for old and new nodes.

```python
def test_memory_update_recomputes_summaries_for_appended_activity():
    store = create_graph_store()
    store.replace_graph(
        "graph_demo",
        [
            GraphDocument(
                graph_id="graph_demo",
                chunk_id="seed",
                text="梅达多子爵参加战争。",
                entities=[
                    GraphEntity(node_id="agent_1", name="梅达多子爵", entity_type="person", summary="旧简介"),
                    GraphEntity(node_id="event:战争", name="战争", entity_type="event"),
                ],
                relations=[
                    GraphRelation(
                        edge_id="edge_seed",
                        source_node_id="agent_1",
                        target_node_id="event:战争",
                        relation_type="PARTICIPATES_IN",
                        fact="梅达多子爵参加战争",
                        evidence_text="梅达多子爵参加战争。",
                    )
                ],
            )
        ],
    )
    updater = LocalGraphMemoryUpdater(
        graph_id="graph_demo",
        graph_store=store,
        memory_runtime=_NoopMemoryRuntime(),
        simulation_orchestrator=_NoopSimulationOrchestrator(),
    )

    updater.add_activity(AgentActivity(... action_type="CREATE_POST" ...))
    updater.flush()

    snapshot = store.get_graph_snapshot("graph_demo")
    assert all(node.summary for node in snapshot.nodes)
    assert any("发布了帖子" in node.summary for node in snapshot.nodes if node.node_id == "agent_1")
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_local_graph_memory_updater.py -q
```

Expected: FAIL because summaries are not recomputed for appended memory docs.

- [ ] **Step 3: Re-enrich memory documents before replace_graph**

Import `GraphEnrichmentService`.

In `_persist_activities`, after building `documents`:

```python
documents = GraphEnrichmentService().enrich_documents(self.graph_id, documents)
```

Use a helper method so errors can be logged and original docs preserved.

- [ ] **Step 4: Run memory updater tests**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_local_graph_memory_updater.py -q
```

Expected: PASS.

---

### Task 5: Real Project Rebuild And Browser Verification

**Files:**
- No new source files unless tests reveal gaps.

- [ ] **Step 1: Run backend target tests**

Run:

```bash
cd backend && GRAPH_QWEN_NORMALIZER_ENABLED=0 GRAPH_QWEN_SCHEMA_JUDGE_ENABLED=0 GRAPH_QWEN_RELATION_ENHANCEMENT_ENABLED=0 GRAPH_QWEN_STRUCTURED_EXTRACTION_ENABLED=0 ../.tools/bin/uv run python -m pytest tests/services/test_graph_enrichment_service.py tests/services/test_graph_store_types.py tests/services/test_graph_ingestion_service.py tests/services/test_local_graph_memory_updater.py tests/services/test_local_graph_service.py tests/services/test_chinese_ie_runtime.py tests/services/test_chinese_ie_event_extraction.py tests/services/test_graph_builder_service.py tests/api/test_graph_build_route.py tests/services/test_span_filters.py tests/services/test_specialized_extractors.py tests/services/test_relation_type_expansion.py -q
```

Expected: PASS.

- [ ] **Step 2: Run frontend build**

Run:

```bash
cd frontend && npm run build
```

Expected: PASS.

- [ ] **Step 3: Rebuild real project graph**

Run the existing local rebuild snippet for `proj_16138f2e65c2` with `allow_llm=False` and `allow_paddle=False`.

Expected: graph has no isolated nodes and summaries are non-empty.

- [ ] **Step 4: Verify API output**

Run:

```bash
curl -m 30 -s http://localhost:5001/api/graph/data/mirofish_cf3c6a608f4c44c2 | jq '.success, (.data.nodes | length), (.data.edges | length), ([.data.nodes[] | select((.summary // "") == "")] | length)'
```

Expected: `true`, non-zero nodes/edges, empty-summary count `0`.

- [ ] **Step 5: Verify browser**

Run:

```bash
npx --yes playwright-cli open http://localhost:3000/process/proj_16138f2e65c2 --browser chrome
npx --yes playwright-cli snapshot
npx --yes playwright-cli close
```

Expected: graph loads, no loading hang, right panel shows completed graph counts, node labels are not dominated by noisy fragments.

---

## Self-Review

- Spec coverage: connectivity policy, summary policy, serialization, simulation refresh, non-blocking enrichment, and browser verification are covered.
- Placeholder scan: no TBD/TODO placeholders remain.
- Type consistency: `GraphEntity.summary`, `GraphEntity.attributes`, `GraphEnrichmentService.enrich_documents()`, and `GraphSnapshot.to_dict()` are consistently named.
