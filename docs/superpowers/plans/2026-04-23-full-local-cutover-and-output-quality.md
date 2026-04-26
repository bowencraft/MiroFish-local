# Full Local Cutover And Output Quality Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish as much of [PLAN.md](/Users/bowenwang/Desktop/mirofish/PLAN.md) as possible by replacing the remaining transitional graph/runtime pieces with the intended local stack, improving real-case extraction quality, and tightening end-to-end runtime validation.

**Architecture:** Keep `GraphBuildProduct` and `GraphReadProduct` as the stable service boundary, but push the internals closer to the target stack: Graphiti-backed isolated runtime, LangGraph/LangMem-driven simulation memory orchestration, and a stronger Chinese IE pipeline that performs document-level canonicalization and relation cleanup on real long-form texts. Treat the Calvino PDF and the existing real-project smoke text as first-class acceptance inputs, not ad hoc checks.

**Tech Stack:** Flask, Neo4j, Qdrant, Graphiti isolated runtime, LangGraph, LangMem, PaddleNLP UIE/PP-UIE, Qwen, pytest, pypdf.

---

## File Structure

### New files
- `backend/app/services/chinese_ie/canonicalization.py`
- `backend/app/services/chinese_ie/quality_rules.py`
- `backend/app/services/chinese_ie/relation_cleanup.py`
- `backend/app/services/graphiti_runtime/native_contract.py`
- `backend/app/services/memory_runtime/simulation_orchestrator.py`
- `backend/tests/integration/test_graphiti_native_contract.py`
- `backend/tests/integration/test_real_case_output_quality.py`
- `backend/scripts/run_real_case_output_report.py`
- `docs/architecture/full-local-cutover-status.md`

### Modified files
- `backend/app/services/chinese_ie/candidate_extractors.py`
- `backend/app/services/chinese_ie/runtime.py`
- `backend/app/services/chinese_ie/pipeline.py`
- `backend/app/services/chinese_ie/normalizers.py`
- `backend/app/services/chinese_ie/batch_normalizers.py`
- `backend/app/services/chinese_ie/evaluators.py`
- `backend/app/services/graph_product/build_product.py`
- `backend/app/services/graph_product/read_product.py`
- `backend/app/services/graphiti_runtime/runtime.py`
- `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- `backend/app/services/graphiti_runtime/search_adapter.py`
- `backend/app/services/local_graph_memory_updater.py`
- `backend/app/services/simulation_runner.py`
- `backend/scripts/run_real_project_graph_smoke.py`
- `backend/scripts/run_calvino_graph_eval.py`
- `backend/tests/integration/test_calvino_pdf_graph_eval.py`
- `backend/tests/integration/test_real_project_graph_flow.py`
- `backend/tests/integration/test_langgraph_memory_runtime.py`
- `backend/tests/services/test_local_graph_memory_updater.py`
- `.env.example`
- `README.md`
- `README-ZH.md`

### Responsibilities
- `canonicalization.py`: document-level canonical naming, alias merge, duplicate suppression.
- `quality_rules.py` and `relation_cleanup.py`: post-extraction rules that delete obviously wrong nodes/edges and enforce ontology-driven relation cleanup.
- `native_contract.py`: define what the isolated Graphiti runtime must support to count as “native enough” for the current phase.
- `simulation_orchestrator.py`: move simulation memory writes from a passive checkpoint side effect to an explicit LangGraph/LangMem-backed runtime step.
- `test_real_case_output_quality.py` and `run_real_case_output_report.py`: lock in real-case node/edge quality expectations for the Calvino PDF and the existing smoke text.

## Task 1: Add real-case output quality regression for Calvino and smoke text

**Files:**
- Create: `backend/tests/integration/test_real_case_output_quality.py`
- Create: `backend/scripts/run_real_case_output_report.py`
- Modify: `backend/tests/integration/test_calvino_pdf_graph_eval.py`

- [ ] **Step 1: Write the failing quality regression tests**

```python
from scripts.run_real_case_output_report import build_real_case_output_report


def test_calvino_real_case_output_quality():
    report = build_real_case_output_report()["calvino"]
    assert report["person_node_count"] >= 12
    assert report["duplicate_name_clusters"] <= 2
    assert report["noisy_person_nodes"] <= 4
    assert report["edge_count"] >= 2


def test_smoke_text_output_quality():
    report = build_real_case_output_report()["smoke"]
    assert report["node_count"] >= 4
    assert report["edge_count"] >= 2
    assert "梅达多" in report["person_names"]
    assert "阿达尔达" in report["person_names"]
```

- [ ] **Step 2: Run the tests to verify failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_case_output_quality.py -v`
Expected: FAIL because the reporting script and metrics do not exist yet.

- [ ] **Step 3: Implement the reporting script**

```python
# backend/scripts/run_real_case_output_report.py
def build_real_case_output_report() -> dict[str, dict[str, object]]:
    return {
        "calvino": _build_case_report("calvino_medardo_report"),
        "smoke": _build_smoke_report(),
    }
```

The implementation should:
- build both cases through `GraphBuildProduct`
- collect node names, edge relation types, duplicate clusters, and noise counts
- expose a stable JSON shape for regression tests and manual inspection

- [ ] **Step 4: Run the tests to verify they pass or expose the next real gap**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_case_output_quality.py -v`
Expected: either PASS or fail with concrete quality gaps that will be addressed by Tasks 2 and 3.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/integration/test_real_case_output_quality.py backend/scripts/run_real_case_output_report.py backend/tests/integration/test_calvino_pdf_graph_eval.py
git commit -m "test: add real case output quality regression"
```

## Task 2: Tighten Chinese IE canonicalization and noisy-node suppression

**Files:**
- Create: `backend/app/services/chinese_ie/canonicalization.py`
- Create: `backend/app/services/chinese_ie/quality_rules.py`
- Modify: `backend/app/services/chinese_ie/candidate_extractors.py`
- Modify: `backend/app/services/chinese_ie/pipeline.py`
- Modify: `backend/app/services/chinese_ie/normalizers.py`
- Modify: `backend/app/services/chinese_ie/batch_normalizers.py`

- [ ] **Step 1: Write the failing canonicalization test**

```python
from app.services.chinese_ie.canonicalization import canonicalize_entities


def test_canonicalize_entities_merges_spaced_name_variants():
    entities = [
        {"id": "person:梅达多", "name": "梅达多", "entity_type": "person", "aliases": []},
        {"id": "person:梅 达 多", "name": "梅 达 多", "entity_type": "person", "aliases": []},
        {"id": "person:梅达多子爵", "name": "梅达多子爵", "entity_type": "person", "aliases": []},
    ]
    canonical = canonicalize_entities(entities)
    assert len(canonical) == 1
    assert canonical[0]["name"] == "梅达多"
```

- [ ] **Step 2: Run the test to verify failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_case_output_quality.py::test_calvino_real_case_output_quality -v`
Expected: FAIL because duplicate-name cleanup is not document-level yet.

- [ ] **Step 3: Implement canonicalization and quality rules**

```python
# backend/app/services/chinese_ie/canonicalization.py
def canonicalize_entities(entities: list[dict]) -> list[dict]:
    # normalize whitespace, remove obvious role suffixes, merge aliases
    ...


# backend/app/services/chinese_ie/quality_rules.py
def filter_noisy_entities(entities: list[dict]) -> list[dict]:
    # drop URL fragments, long reference strings, citation tails, and generic role-less junk
    ...
```

The pipeline changes should:
- canonicalize person names after candidate extraction
- keep aliases for merged variants
- filter clearly noisy person/event nodes before document assembly

- [ ] **Step 4: Run the quality tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_case_output_quality.py tests/integration/test_calvino_pdf_graph_eval.py -v`
Expected: PASS or show only relation-quality gaps remaining.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/chinese_ie/canonicalization.py backend/app/services/chinese_ie/quality_rules.py backend/app/services/chinese_ie/candidate_extractors.py backend/app/services/chinese_ie/pipeline.py backend/app/services/chinese_ie/normalizers.py backend/app/services/chinese_ie/batch_normalizers.py backend/tests/integration/test_real_case_output_quality.py backend/tests/integration/test_calvino_pdf_graph_eval.py
git commit -m "feat: improve real case canonicalization and noise cleanup"
```

## Task 3: Strengthen ontology-constrained relation construction for long-form Chinese texts

**Files:**
- Create: `backend/app/services/chinese_ie/relation_cleanup.py`
- Modify: `backend/app/services/chinese_ie/candidate_extractors.py`
- Modify: `backend/app/services/chinese_ie/runtime.py`
- Modify: `backend/app/services/chinese_ie/evaluators.py`
- Modify: `backend/tests/integration/test_real_case_output_quality.py`

- [ ] **Step 1: Write the failing relation-quality test**

```python
def test_calvino_real_case_has_at_least_two_meaningful_edges():
    report = build_real_case_output_report()["calvino"]
    assert report["edge_count"] >= 2
    assert report["related_to_only_ratio"] < 1.0
```

- [ ] **Step 2: Run the test to verify failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_case_output_quality.py::test_calvino_real_case_has_at_least_two_meaningful_edges -v`
Expected: FAIL because the current Calvino output only has one weak edge.

- [ ] **Step 3: Implement relation cleanup and fallback relation expansion**

```python
# backend/app/services/chinese_ie/relation_cleanup.py
def build_clean_relations(text: str, ontology: dict, entities: list[dict], candidates: list[dict]) -> list[dict]:
    # keep ontology-valid edges
    # demote weak edges
    # add evidence-backed edges from long-text fallback patterns only when ontology allows
    ...
```

Use this to:
- reject edges whose source/target types do not match ontology
- reduce wrong `INHERITS -> person` edges in the smoke case
- expand long-text relation candidates only when supported by evidence spans

- [ ] **Step 4: Run quality tests and smoke**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_case_output_quality.py tests/integration/test_real_project_graph_flow.py -v`
Expected: PASS with stronger edge quality.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/chinese_ie/relation_cleanup.py backend/app/services/chinese_ie/candidate_extractors.py backend/app/services/chinese_ie/runtime.py backend/app/services/chinese_ie/evaluators.py backend/tests/integration/test_real_case_output_quality.py backend/tests/integration/test_real_project_graph_flow.py
git commit -m "feat: strengthen ontology constrained relation quality"
```

## Task 4: Define and verify the Graphiti isolated native contract

**Files:**
- Create: `backend/app/services/graphiti_runtime/native_contract.py`
- Modify: `backend/app/services/graphiti_runtime/runtime.py`
- Modify: `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- Modify: `backend/app/services/graphiti_runtime/search_adapter.py`
- Create: `backend/tests/integration/test_graphiti_native_contract.py`

- [ ] **Step 1: Write the failing contract test**

```python
from app.services.graphiti_runtime.native_contract import GraphitiNativeContract


def test_graphiti_native_contract_reports_build_search_capabilities():
    contract = GraphitiNativeContract.from_settings(...)
    assert contract.supports_build is True
    assert contract.supports_search is True
    assert contract.mode == "isolated"
```

- [ ] **Step 2: Run the test to verify failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_graphiti_native_contract.py -v`
Expected: FAIL because the explicit native-contract object does not exist yet.

- [ ] **Step 3: Implement the contract layer**

```python
# backend/app/services/graphiti_runtime/native_contract.py
@dataclass(frozen=True)
class GraphitiNativeContract:
    mode: str
    supports_build: bool
    supports_search: bool
    supports_shared_state: bool
```

Make the runtime and adapters expose this contract so the rest of the code can explicitly tell whether Graphiti is acting as the active backend rather than a hidden compatibility shim.

- [ ] **Step 4: Run Graphiti integration tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_graphiti_native_contract.py tests/integration/test_real_project_graph_flow.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/graphiti_runtime/native_contract.py backend/app/services/graphiti_runtime/runtime.py backend/app/services/graphiti_runtime/ingestion_adapter.py backend/app/services/graphiti_runtime/search_adapter.py backend/tests/integration/test_graphiti_native_contract.py
git commit -m "feat: formalize graphiti isolated native contract"
```

## Task 5: Move simulation runtime orchestration onto LangGraph/LangMem-backed flow

**Files:**
- Create: `backend/app/services/memory_runtime/simulation_orchestrator.py`
- Modify: `backend/app/services/local_graph_memory_updater.py`
- Modify: `backend/app/services/simulation_runner.py`
- Modify: `backend/tests/integration/test_langgraph_memory_runtime.py`
- Modify: `backend/tests/services/test_local_graph_memory_updater.py`

- [ ] **Step 1: Write the failing orchestration test**

```python
def test_simulation_runner_uses_memory_orchestrator_for_writeback():
    report = run_simulation_memory_orchestrator_smoke()
    assert report["checkpoint_writes"] >= 1
    assert report["orchestrator_backend"] in {"langgraph", "langmem"}
```

- [ ] **Step 2: Run the test to verify failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_langgraph_memory_runtime.py::test_simulation_runner_uses_memory_orchestrator_for_writeback -v`
Expected: FAIL because simulation still writes checkpoints as an updater side effect, not through a dedicated orchestrator.

- [ ] **Step 3: Implement the simulation orchestrator**

```python
# backend/app/services/memory_runtime/simulation_orchestrator.py
class SimulationMemoryOrchestrator:
    def persist_batch(self, graph_id: str, activities: list[dict]) -> dict[str, object]:
        ...
```

Wire `LocalGraphMemoryUpdater` and `SimulationRunner` through this orchestrator so simulation write-back is explicitly owned by the LangGraph/LangMem runtime path.

- [ ] **Step 4: Run memory runtime tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/services/test_local_graph_memory_updater.py tests/integration/test_langgraph_memory_runtime.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/memory_runtime/simulation_orchestrator.py backend/app/services/local_graph_memory_updater.py backend/app/services/simulation_runner.py backend/tests/integration/test_langgraph_memory_runtime.py backend/tests/services/test_local_graph_memory_updater.py
git commit -m "feat: orchestrate simulation memory through langgraph runtime"
```

## Task 6: Tighten real-project end-to-end acceptance against PLAN.md

**Files:**
- Modify: `backend/scripts/run_real_project_graph_smoke.py`
- Modify: `backend/app/services/graph_product/build_product.py`
- Modify: `backend/app/services/graph_product/read_product.py`
- Modify: `backend/tests/integration/test_real_project_graph_flow.py`

- [ ] **Step 1: Write the failing acceptance test**

```python
def test_real_project_flow_matches_plan_acceptance_shape():
    report = run_real_project_graph_flow()
    assert report["build_status"] == "completed"
    assert report["statistics_ok"] is True
    assert report["search_count"] > 0
    assert report["invalid_edge_count"] == 0
```

- [ ] **Step 2: Run the test to verify failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_project_graph_flow.py::test_real_project_flow_matches_plan_acceptance_shape -v`
Expected: FAIL if the smoke still emits ontology-invalid edges.

- [ ] **Step 3: Add acceptance reporting fields**

```python
# backend/scripts/run_real_project_graph_smoke.py
return {
    ...,
    "invalid_edge_count": invalid_edge_count,
    "person_names": [...],
    "relation_types": [...],
}
```

Use this report to ensure the smoke case is closer to the intended PLAN acceptance, not just “non-empty graph”.

- [ ] **Step 4: Run end-to-end tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_project_graph_flow.py tests/integration/test_real_case_output_quality.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/scripts/run_real_project_graph_smoke.py backend/app/services/graph_product/build_product.py backend/app/services/graph_product/read_product.py backend/tests/integration/test_real_project_graph_flow.py backend/tests/integration/test_real_case_output_quality.py
git commit -m "test: tighten real project acceptance against plan"
```

## Task 7: Document the exact remaining deltas to full PLAN.md replacement

**Files:**
- Create: `docs/architecture/full-local-cutover-status.md`
- Modify: `.env.example`
- Modify: `README.md`
- Modify: `README-ZH.md`

- [ ] **Step 1: Write the failing docs checklist**

```markdown
- Missing: exact statement of what is now complete
- Missing: exact statement of what is still not Graphiti-native
- Missing: real-case output quality caveats and commands
```

- [ ] **Step 2: Add the status document**

```markdown
# Full Local Cutover Status

Completed:
1. ...

Still pending:
1. ...
```

Include:
- whether MiroFish is “fully replaced” or only “locally runnable on the new main path”
- the latest Calvino and smoke validation commands
- the exact remaining non-native pieces, if any

- [ ] **Step 3: Verify docs references**

Run: `cd /Users/bowenwang/Desktop/mirofish && rg -n "fully replaced|Calvino|Graphiti-native|LangGraph|LangMem" .env.example README.md README-ZH.md docs/architecture`
Expected: matching lines in all updated docs.

- [ ] **Step 4: Commit**

```bash
git add docs/architecture/full-local-cutover-status.md .env.example README.md README-ZH.md
git commit -m "docs: document full local cutover status"
```

## Task 8: Final verification pass against the intended stack

**Files:**
- No new code required
- Verify the files touched in Tasks 1-7

- [ ] **Step 1: Run the focused regression suite**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python -m pytest tests/integration/test_real_case_output_quality.py tests/integration/test_calvino_pdf_graph_eval.py tests/integration/test_real_project_graph_flow.py tests/integration/test_graphiti_native_contract.py tests/integration/test_langgraph_memory_runtime.py tests/services/test_local_graph_memory_updater.py -v`
Expected: PASS

- [ ] **Step 2: Run the command-line acceptance scripts**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_calvino_graph_eval.py`
Expected: JSON summary with `passes=true`

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_real_case_output_report.py`
Expected: JSON report for `calvino` and `smoke`

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && GRAPH_RUNTIME_BACKEND=graphiti GRAPHITI_EXECUTION_MODE=isolated GRAPHITI_PYTHON_BIN=.venv/bin/python GRAPHITI_HELPER_SCRIPT=/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_isolated_bridge.py GRAPHITI_STATE_FILE=/tmp/mirofish-graphiti-state.json ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py`
Expected: JSON summary with `runtime_backend=graphiti`

- [ ] **Step 3: Commit final verification-only fallout if docs or fixtures changed**

```bash
git status --short
```

Expected: clean working tree or only deliberate doc/log updates.

## Deferred Next Phase

After this plan completes, the next plan should narrow to:

1. Replacing the isolated Graphiti contract with a same-environment Graphiti-native runtime if the dependency conflict is solved upstream.
2. Expanding the high-complexity corpus beyond the current Calvino fixture and the smoke text.
3. Adding quantitative comparison dashboards for old-path, current optimized path, and later Graphiti-native path outputs.

## Self-Review

### Spec coverage
- “尽量完成 PLAN.md 中规划的所有内容”: covered by Tasks 2-7, which directly target canonicalization, relation quality, Graphiti runtime status, memory orchestration, and end-to-end acceptance.
- “包括上面列出来的没有完成的部分”: covered by Tasks 4-7, which target the still-missing Graphiti-native boundary, fuller LangGraph/LangMem orchestration, and explicit status documentation.
- “按照前述的真实案例结果，再次优化输出”: covered by Tasks 1-3 and Task 6, which treat Calvino and the smoke case as hard regression targets.

### Placeholder scan
- No `TODO`, `TBD`, or “implement later” placeholders remain in task steps.
- Each task contains explicit files, test intent, commands, and commit boundaries.

### Type consistency
- `GraphBuildProduct` / `GraphReadProduct` remain the product-layer boundary across tasks.
- `GraphitiNativeContract` is introduced once and reused consistently.
- `build_real_case_output_report()` is used consistently as the output-quality reporting entrypoint.
