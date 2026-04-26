# Real Project Cutover And Memory Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish the next stage of the local optimized graph migration by making the pipeline run cleanly in the real `mirofish` app flow, improving relation/event quality on multiple bad cases, resolving the `Graphiti` runtime cutover blocker, and introducing actual `LangGraph/LangMem` runtime memory integration.

**Architecture:** Keep the current `GraphBuildProduct` / `GraphReadProduct` boundary and continue layering changes beneath it. First strengthen the optimized Chinese IE path and regression corpus, then close the real-project runtime gaps, then resolve the `Graphiti` dependency/runtime cutover, and finally attach `LangGraph/LangMem` to real graph-memory orchestration instead of the current read-only scaffold.

**Tech Stack:** Flask, Neo4j/Qdrant, PaddlePaddle/PaddleNLP UIE, OpenAI-compatible Qwen API, Graphiti, LangGraph, LangMem, pytest.

---

## File Structure

### New files
- `backend/tests/fixtures/graph_bad_cases/family_succession/input.json`
- `backend/tests/fixtures/graph_bad_cases/family_succession/expected_quality.json`
- `backend/tests/fixtures/graph_bad_cases/political_network/input.json`
- `backend/tests/fixtures/graph_bad_cases/political_network/expected_quality.json`
- `backend/tests/integration/test_real_project_graph_flow.py`
- `backend/tests/integration/test_langgraph_memory_runtime.py`
- `backend/tests/services/test_graphiti_runtime_adapter.py`
- `backend/app/services/chinese_ie/relation_candidates.py`
- `backend/app/services/chinese_ie/quality_reports.py`
- `backend/app/services/graphiti_runtime/search_adapter.py`
- `backend/app/services/memory_runtime/langgraph_runner.py`
- `backend/app/services/memory_runtime/langmem_store.py`
- `backend/app/services/memory_runtime/__init__.py`
- `backend/scripts/run_real_project_graph_smoke.py`
- `backend/scripts/run_memory_runtime_smoke.py`
- `docs/architecture/real-project-cutover-and-memory-integration.md`

### Modified files
- `backend/app/services/chinese_ie/candidate_extractors.py`
- `backend/app/services/chinese_ie/pipeline.py`
- `backend/app/services/chinese_ie/batch_normalizers.py`
- `backend/app/services/chinese_ie/evaluators.py`
- `backend/app/services/chinese_ie/runtime.py`
- `backend/app/services/graph_product/build_product.py`
- `backend/app/services/graph_product/read_product.py`
- `backend/app/services/graph_query_service.py`
- `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- `backend/app/services/graphiti_runtime/runtime.py`
- `backend/app/services/memory_scaffold/runtime.py`
- `backend/app/config.py`
- `backend/requirements.txt`
- `backend/pyproject.toml`
- `.env.example`
- `README.md`
- `README-ZH.md`

### Responsibilities
- `chinese_ie/*`: improve candidate richness, relation quality, and quality reporting across real bad cases.
- `graphiti_runtime/*`: move from scaffold to real runtime/search cutover behind the product layer.
- `memory_runtime/*`: host the real `LangGraph/LangMem` orchestration layer once cutover begins.
- `tests/integration/*`: prove the pipeline works in the actual repo flow, not only in isolated service tests.

### Task 1: Expand bad-case corpus and add relation/event quality targets

**Files:**
- Create: `backend/tests/fixtures/graph_bad_cases/family_succession/input.json`
- Create: `backend/tests/fixtures/graph_bad_cases/family_succession/expected_quality.json`
- Create: `backend/tests/fixtures/graph_bad_cases/political_network/input.json`
- Create: `backend/tests/fixtures/graph_bad_cases/political_network/expected_quality.json`
- Create: `backend/app/services/chinese_ie/quality_reports.py`
- Modify: `backend/app/services/chinese_ie/evaluators.py`
- Modify: `backend/scripts/run_graph_bad_case_eval.py`
- Test: `backend/tests/integration/test_graph_bad_case_regression.py`

- [ ] **Step 1: Write the failing multi-fixture regression test**

```python
def test_all_bad_case_fixtures_meet_minimum_relation_quality():
    fixture_names = {"medardo_inheritance", "family_succession", "political_network"}
    report = run_fixture_suite(fixture_names)
    assert report["passes"] is True
    assert report["fixture_count"] == 3
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_graph_bad_case_regression.py -v`

Expected: FAIL because only one fixture exists and the evaluator does not aggregate relation/event metrics yet.

- [ ] **Step 3: Add richer quality metrics**

```python
# backend/app/services/chinese_ie/evaluators.py
class GraphQualityEvaluator:
    def evaluate(...):
        relation_types = Counter(edge["relation_type"] for edge in edges)
        return {
            "passes": ...,
            "duplicate_name_clusters": duplicate_clusters,
            "edge_count": edge_count,
            "event_node_count": event_node_count,
            "distinct_relation_types": len(relation_types),
        }
```

- [ ] **Step 4: Add two more real bad-case fixtures**

```json
{
  "max_duplicate_name_clusters": 0,
  "min_edge_count": 3,
  "require_event_nodes": true,
  "min_distinct_relation_types": 2
}
```

- [ ] **Step 5: Run the suite and script**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_evaluators.py tests/integration/test_graph_bad_case_regression.py -v`

Expected: PASS.

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_graph_bad_case_eval.py`

Expected: prints three fixture summaries and overall PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/tests/fixtures/graph_bad_cases backend/app/services/chinese_ie/evaluators.py backend/app/services/chinese_ie/quality_reports.py backend/scripts/run_graph_bad_case_eval.py backend/tests/integration/test_graph_bad_case_regression.py
git commit -m "test: expand graph bad-case quality gates"
```

### Task 2: Improve relation and event candidate extraction so the optimized path no longer depends on heuristic semantics

**Files:**
- Create: `backend/app/services/chinese_ie/relation_candidates.py`
- Modify: `backend/app/services/chinese_ie/candidate_extractors.py`
- Modify: `backend/app/services/chinese_ie/pipeline.py`
- Modify: `backend/app/services/chinese_ie/batch_normalizers.py`
- Test: `backend/tests/services/test_chinese_ie_event_extraction.py`
- Test: `backend/tests/services/test_chinese_ie_pipeline.py`

- [ ] **Step 1: Write the failing relation-candidate test**

```python
def test_paddle_candidates_include_relation_hints():
    extractor = PaddleUICandidateExtractor(...)
    result = extractor.extract("梅达多继承了头衔，阿达尔达反对这次继承。", ontology)
    assert result["relation_candidates"][0]["relation_type"] == "INHERITS"
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_event_extraction.py -v`

Expected: FAIL because the extractor only emits entities/events and no relation candidates.

- [ ] **Step 3: Add relation-candidate extraction**

```python
# backend/app/services/chinese_ie/relation_candidates.py
def extract_relation_candidates(text: str, ontology: dict, payload: dict) -> list[dict]:
    return [{"source_name": "...", "target_name": "...", "relation_type": "INHERITS", "evidence_text": text}]
```

```python
# backend/app/services/chinese_ie/candidate_extractors.py
return {
    "entities": entities,
    "relations": [],
    "events": events,
    "relation_candidates": extract_relation_candidates(text, ontology, payload),
}
```

- [ ] **Step 4: Feed relation candidates into batch normalization**

```python
class BatchQwenChineseNormalizer:
    def normalize(self, candidates, ontology):
        prompt = build_document_normalization_prompt(candidates, ontology)
        return self._llm_client.complete_json(prompt)
```

- [ ] **Step 5: Run the extraction and normalization tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_event_extraction.py tests/services/test_chinese_ie_pipeline.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/relation_candidates.py backend/app/services/chinese_ie/candidate_extractors.py backend/app/services/chinese_ie/pipeline.py backend/app/services/chinese_ie/batch_normalizers.py backend/tests/services/test_chinese_ie_event_extraction.py backend/tests/services/test_chinese_ie_pipeline.py
git commit -m "feat: enrich optimized ie relation and event candidates"
```

### Task 3: Prove the optimized pipeline runs in the real `mirofish` application flow

**Files:**
- Create: `backend/tests/integration/test_real_project_graph_flow.py`
- Create: `backend/scripts/run_real_project_graph_smoke.py`
- Modify: `backend/app/services/graph_product/build_product.py`
- Modify: `backend/app/services/graph_query_service.py`
- Modify: `README.md`
- Modify: `README-ZH.md`

- [ ] **Step 1: Write the failing real-flow integration test**

```python
def test_real_project_graph_flow_builds_and_reads_same_graph():
    report = run_real_project_graph_flow()
    assert report["build_status"] == "completed"
    assert report["node_count"] > 0
    assert report["statistics_ok"] is True
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_real_project_graph_flow.py -v`

Expected: FAIL because the smoke helper does not exist yet.

- [ ] **Step 3: Add a repo-level smoke helper**

```python
# backend/scripts/run_real_project_graph_smoke.py
def main():
    # Load a saved fixture, build the graph, query statistics/search, print summary JSON.
    ...
```

- [ ] **Step 4: Keep the test bound to the actual product-layer path**

```python
product = create_graph_build_product(...)
result = product.build(request)
stats = GraphQueryService(...).get_graph_statistics(result.graph_id)
```

- [ ] **Step 5: Run the smoke integration**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_real_project_graph_flow.py tests/api/test_graph_build_route.py tests/api/test_simulation_entity_routes.py -v`

Expected: PASS.

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py`

Expected: prints a completed summary for the real app flow.

- [ ] **Step 6: Commit**

```bash
git add backend/tests/integration/test_real_project_graph_flow.py backend/scripts/run_real_project_graph_smoke.py backend/app/services/graph_product/build_product.py backend/app/services/graph_query_service.py README.md README-ZH.md
git commit -m "test: add real mirofish graph flow smoke coverage"
```

### Task 4: Resolve the `Graphiti` runtime cutover blocker and switch the bridge from scaffold to active backend

**Files:**
- Modify: `backend/app/config.py`
- Modify: `backend/app/services/graphiti_runtime/runtime.py`
- Modify: `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- Create: `backend/app/services/graphiti_runtime/search_adapter.py`
- Modify: `backend/app/services/graph_product/build_product.py`
- Modify: `backend/app/services/graph_query_service.py`
- Modify: `backend/requirements.txt`
- Modify: `backend/pyproject.toml`
- Test: `backend/tests/services/test_graphiti_runtime_adapter.py`

- [ ] **Step 1: Write the failing Graphiti adapter tests**

```python
def test_graphiti_adapter_handles_build_and_search_without_fallback():
    adapter = GraphitiIngestionAdapter(...)
    result = adapter.persist_graph_document(...)
    assert result.graph_id == "graph_demo"
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_graphiti_runtime_adapter.py -v`

Expected: FAIL because the adapter still delegates blindly to fallback and search adapter does not exist.

- [ ] **Step 3: Resolve the dependency conflict**

```toml
# backend/pyproject.toml
"neo4j>=5.26.0,<6",
"graphiti-core==0.28.2",
```

```txt
# backend/requirements.txt
neo4j>=5.26.0,<6
graphiti-core==0.28.2
```

- [ ] **Step 4: Add active Graphiti runtime/search adapters**

```python
# backend/app/services/graphiti_runtime/search_adapter.py
class GraphitiSearchAdapter:
    def get_graph_statistics(self, graph_id: str) -> dict:
        ...
```

- [ ] **Step 5: Run adapter and query tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_graphiti_runtime_adapter.py tests/services/test_graph_query_service.py tests/services/test_graph_build_product.py -v`

Expected: PASS with `GRAPH_RUNTIME_BACKEND=graphiti`.

- [ ] **Step 6: Commit**

```bash
git add backend/app/config.py backend/app/services/graphiti_runtime backend/app/services/graph_product/build_product.py backend/app/services/graph_query_service.py backend/requirements.txt backend/pyproject.toml backend/tests/services/test_graphiti_runtime_adapter.py
git commit -m "feat: cut graph runtime over to graphiti backend"
```

### Task 5: Replace the current memory scaffold with actual `LangGraph/LangMem` runtime memory orchestration

**Files:**
- Create: `backend/app/services/memory_runtime/__init__.py`
- Create: `backend/app/services/memory_runtime/langgraph_runner.py`
- Create: `backend/app/services/memory_runtime/langmem_store.py`
- Modify: `backend/app/services/memory_scaffold/runtime.py`
- Modify: `backend/app/services/graph_product/read_product.py`
- Test: `backend/tests/integration/test_langgraph_memory_runtime.py`

- [ ] **Step 1: Write the failing LangGraph runtime test**

```python
def test_langgraph_memory_runtime_persists_and_reads_checkpoint_state():
    runtime = build_memory_runtime()
    state = runtime.save(graph_id="graph_demo", payload={"checkpoint": "c1"})
    assert state.checkpoint_id == "c1"
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_langgraph_memory_runtime.py -v`

Expected: FAIL because only the noop memory scaffold exists today.

- [ ] **Step 3: Add real runtime wrappers**

```python
# backend/app/services/memory_runtime/langgraph_runner.py
class LangGraphMemoryRuntime:
    def save(self, graph_id: str, payload: dict) -> GraphMemoryState:
        ...
```

```python
# backend/app/services/memory_runtime/langmem_store.py
class LangMemStore:
    def write_checkpoint(self, graph_id: str, payload: dict) -> str:
        ...
```

- [ ] **Step 4: Wire `GraphReadProduct` to the real runtime**

```python
class GraphReadProduct:
    def __init__(...):
        self._memory_runtime = build_memory_runtime(...)
```

- [ ] **Step 5: Run runtime + read-path tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_langgraph_memory_runtime.py tests/services/test_graph_query_service.py tests/api/test_simulation_entity_routes.py -v`

Expected: PASS, with actual checkpoint reads/writes.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/memory_runtime backend/app/services/memory_scaffold/runtime.py backend/app/services/graph_product/read_product.py backend/tests/integration/test_langgraph_memory_runtime.py
git commit -m "feat: integrate langgraph and langmem runtime memory"
```

### Task 6: Add real-project memory/runtime smoke scripts and close the “can it run in real mirofish” question

**Files:**
- Create: `backend/scripts/run_memory_runtime_smoke.py`
- Modify: `README.md`
- Modify: `README-ZH.md`
- Modify: `docs/architecture/real-project-cutover-and-memory-integration.md`

- [ ] **Step 1: Write the failing smoke checklist in docs**

```markdown
- Missing: graph flow smoke command
- Missing: memory runtime smoke command
- Missing: exact statement of what “real project ready” means
```

- [ ] **Step 2: Add executable smoke commands**

```bash
cd /Users/bowenwang/Desktop/mirofish/backend
../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
../.tools/bin/uv run python scripts/run_memory_runtime_smoke.py
```

- [ ] **Step 3: Define the readiness bar**

```markdown
Real-project-ready means:
1. Graph build succeeds through the real route/product flow.
2. Report/statistics/search consume the same graph.
3. Memory runtime reads/writes a checkpoint through LangGraph/LangMem.
```

- [ ] **Step 4: Run the smoke scripts**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py`

Expected: completed JSON summary.

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_memory_runtime_smoke.py`

Expected: completed JSON summary with memory checkpoint information.

- [ ] **Step 5: Commit**

```bash
git add backend/scripts/run_memory_runtime_smoke.py README.md README-ZH.md docs/architecture/real-project-cutover-and-memory-integration.md
git commit -m "docs: define real project readiness and smoke flows"
```

## Self-Review

### Spec coverage
- “现在可以跑在真实 mirofish 项目中了吗”: covered by Tasks 3 and 6, which explicitly prove and define real-project readiness.
- “引入 langgraph 和 langmem 了吗”: covered by Task 5, which upgrades from scaffold to actual runtime integration.
- “在上面列出的三点基础上，把这两点也作为后续目标”: the plan keeps bad-case expansion, optimized IE quality, and Graphiti cutover, then adds real-project smoke and LangGraph/LangMem runtime integration as explicit later tasks.

### Placeholder scan
- No `TBD`, `TODO`, or vague “improve later” steps remain.
- Deferred work from previous plans is now either an active task or explicitly described as readiness criteria.

### Type consistency
- `GraphStackSettings` remains the central runtime config model.
- `GraphBuildProduct` / `GraphReadProduct` remain the stable product-layer boundary.
- `GraphitiIngestionAdapter`, `GraphitiSearchAdapter`, and the `memory_runtime` classes are introduced behind those boundaries rather than changing routes directly.
