# Graphiti Native Cutover And Calvino Eval Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish the next replacement stage by turning the current Graphiti isolated bridge into a real Graphiti-native runtime path, cutting simulation/runtime memory onto the new stack, and using the supplied Calvino PDF as a high-complexity real-text evaluation fixture.

**Architecture:** Keep `GraphBuildProduct` / `GraphReadProduct` as the stable boundary, but replace the current isolated helper’s in-memory compatibility behavior with a real Graphiti execution path in a dedicated runtime. Add a reproducible PDF-to-eval pipeline so the Calvino report becomes a durable regression asset for extraction quality, graph quality, and runtime smoke checks.

**Tech Stack:** Flask, Graphiti, Neo4j/Qdrant, LangGraph, LangMem, PaddleNLP UIE/PP-UIE, Qwen, pypdf, pytest.

---

## File Structure

### New files
- `backend/app/services/graphiti_runtime/pdf_fixture_loader.py`
- `backend/app/services/graphiti_runtime/isolated_state_store.py`
- `backend/tests/fixtures/graph_bad_cases/calvino_medardo_report/input.json`
- `backend/tests/fixtures/graph_bad_cases/calvino_medardo_report/expected_quality.json`
- `backend/tests/integration/test_calvino_pdf_graph_eval.py`
- `backend/tests/integration/test_graphiti_isolated_runtime_flow.py`
- `backend/scripts/build_calvino_pdf_fixture.py`
- `backend/scripts/run_calvino_graph_eval.py`
- `docs/architecture/calvino-eval-and-graphiti-native-cutover.md`

### Modified files
- `backend/app/services/graphiti_runtime/runtime.py`
- `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- `backend/app/services/graphiti_runtime/search_adapter.py`
- `backend/app/services/graphiti_runtime/__init__.py`
- `backend/scripts/run_graphiti_isolated_bridge.py`
- `backend/scripts/run_real_project_graph_smoke.py`
- `backend/app/services/local_graph_memory_updater.py`
- `backend/app/services/simulation_runner.py`
- `backend/app/services/graph_product/read_product.py`
- `backend/app/services/chinese_ie/evaluators.py`
- `backend/app/services/chinese_ie/quality_reports.py`
- `backend/tests/services/test_graphiti_runtime_adapter.py`
- `backend/tests/services/test_local_graph_memory_updater.py`
- `.env.example`
- `README.md`
- `README-ZH.md`

### Responsibilities
- `graphiti_runtime/*`: move from isolated subprocess compatibility bridge to a real isolated Graphiti runtime contract with shared persistent state.
- `pdf_fixture_loader.py`: normalize extracted PDF text into reproducible fixture content for evaluation.
- `calvino_*` fixtures/tests/scripts: turn the supplied Calvino report into a stable, high-complexity regression/eval target.
- `simulation_runner` + `local_graph_memory_updater`: cut runtime write-back onto the new memory path instead of leaving it on the old local-only lane.

### Task 1: Turn the supplied Calvino PDF into a stable evaluation fixture

**Files:**
- Create: `backend/app/services/graphiti_runtime/pdf_fixture_loader.py`
- Create: `backend/tests/fixtures/graph_bad_cases/calvino_medardo_report/input.json`
- Create: `backend/tests/fixtures/graph_bad_cases/calvino_medardo_report/expected_quality.json`
- Create: `backend/scripts/build_calvino_pdf_fixture.py`
- Test: `backend/tests/integration/test_calvino_pdf_graph_eval.py`

- [ ] **Step 1: Write the failing fixture-build test**

```python
def test_calvino_pdf_fixture_builder_extracts_nonempty_text():
    payload = build_calvino_pdf_fixture()
    assert payload["graph_id"] == "graph_calvino_medardo_report"
    assert "梅达多" in payload["text"]
    assert len(payload["text"]) > 3000
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_calvino_pdf_graph_eval.py::test_calvino_pdf_fixture_builder_extracts_nonempty_text -v`
Expected: FAIL because the fixture builder does not exist yet.

- [ ] **Step 3: Implement the PDF fixture loader**

```python
# backend/app/services/graphiti_runtime/pdf_fixture_loader.py
from pathlib import Path
from pypdf import PdfReader


def load_calvino_pdf_text(pdf_path: str) -> str:
    reader = PdfReader(pdf_path)
    raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    normalized = raw_text.replace("\n", "").replace("  ", " ").strip()
    return normalized
```

```python
# backend/scripts/build_calvino_pdf_fixture.py
def build_calvino_pdf_fixture() -> dict:
    text = load_calvino_pdf_text("/Users/bowenwang/Desktop/mirofish/references/意欲的断裂与整合：伊塔洛·卡尔维诺《分成两半的子爵》深度文学解构报告.pdf")
    return {
        "graph_id": "graph_calvino_medardo_report",
        "graph_name": "Calvino Medardo Report",
        "text": text,
    }
```

- [ ] **Step 4: Write the initial expected quality fixture**

```json
{
  "max_duplicate_name_clusters": 1,
  "min_edge_count": 6,
  "require_event_nodes": true,
  "min_distinct_relation_types": 2
}
```

- [ ] **Step 5: Run the fixture-build test**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_calvino_pdf_graph_eval.py::test_calvino_pdf_fixture_builder_extracts_nonempty_text -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/graphiti_runtime/pdf_fixture_loader.py backend/tests/fixtures/graph_bad_cases/calvino_medardo_report backend/scripts/build_calvino_pdf_fixture.py backend/tests/integration/test_calvino_pdf_graph_eval.py
git commit -m "test: add calvino pdf graph evaluation fixture"
```

### Task 2: Add Calvino-specific graph-quality regression and detection checks

**Files:**
- Modify: `backend/app/services/chinese_ie/evaluators.py`
- Modify: `backend/app/services/chinese_ie/quality_reports.py`
- Create: `backend/scripts/run_calvino_graph_eval.py`
- Test: `backend/tests/integration/test_calvino_pdf_graph_eval.py`

- [ ] **Step 1: Write the failing regression test**

```python
def test_calvino_pdf_fixture_meets_high_complexity_quality_floor():
    report = run_fixture_suite({"calvino_medardo_report"})
    assert report["passes"] is True
    assert report["summaries"][0]["edge_count"] >= 6
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_calvino_pdf_graph_eval.py::test_calvino_pdf_fixture_meets_high_complexity_quality_floor -v`
Expected: FAIL because the fixture is not yet wired into the suite.

- [ ] **Step 3: Extend quality reporting to include a named high-complexity fixture**

```python
# backend/app/services/chinese_ie/quality_reports.py
def run_calvino_eval() -> dict:
    return run_fixture_suite({"calvino_medardo_report"})
```

```python
# backend/scripts/run_calvino_graph_eval.py
def main():
    print(json.dumps(run_calvino_eval(), ensure_ascii=False))
```

- [ ] **Step 4: Tighten evaluator metadata for person-relation density**

```python
class GraphQualityEvaluator:
    def evaluate(...):
        person_nodes = ...
        return {
            ...
            "person_node_count": person_node_count,
            "relation_density": edge_count / max(person_node_count, 1),
        }
```

- [ ] **Step 5: Run the Calvino eval tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_calvino_pdf_graph_eval.py -v`
Expected: PASS

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_calvino_graph_eval.py`
Expected: prints a passing summary for `calvino_medardo_report`.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/evaluators.py backend/app/services/chinese_ie/quality_reports.py backend/scripts/run_calvino_graph_eval.py backend/tests/integration/test_calvino_pdf_graph_eval.py
git commit -m "test: add calvino high-complexity graph regression"
```

### Task 3: Replace the isolated Graphiti helper’s compatibility mode with a persistent isolated runtime contract

**Files:**
- Create: `backend/app/services/graphiti_runtime/isolated_state_store.py`
- Modify: `backend/app/services/graphiti_runtime/runtime.py`
- Modify: `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- Modify: `backend/app/services/graphiti_runtime/search_adapter.py`
- Modify: `backend/scripts/run_graphiti_isolated_bridge.py`
- Test: `backend/tests/integration/test_graphiti_isolated_runtime_flow.py`
- Test: `backend/tests/services/test_graphiti_runtime_adapter.py`

- [ ] **Step 1: Write the failing isolated runtime integration test**

```python
def test_graphiti_isolated_runtime_persists_and_reads_same_graph_snapshot():
    report = run_graphiti_isolated_runtime_flow()
    assert report["build_status"] == "completed"
    assert report["statistics_ok"] is True
    assert report["search_count"] > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_graphiti_isolated_runtime_flow.py -v`
Expected: FAIL because the dedicated isolated runtime flow helper does not exist yet.

- [ ] **Step 3: Move bridge state handling out of the script**

```python
# backend/app/services/graphiti_runtime/isolated_state_store.py
class GraphitiIsolatedStateStore:
    def write_snapshot(self, graph_id: str, snapshot: dict) -> None:
        ...

    def read_snapshot(self, graph_id: str) -> dict | None:
        ...
```

- [ ] **Step 4: Make the helper script use the state store and explicit action handlers**

```python
# backend/scripts/run_graphiti_isolated_bridge.py
def handle(payload):
    if payload["action"] == "persist_graph_document":
        ...
    if payload["action"] == "search_graph":
        ...
```

- [ ] **Step 5: Run the isolated runtime tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_graphiti_runtime_adapter.py tests/integration/test_graphiti_isolated_runtime_flow.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/graphiti_runtime backend/scripts/run_graphiti_isolated_bridge.py backend/tests/services/test_graphiti_runtime_adapter.py backend/tests/integration/test_graphiti_isolated_runtime_flow.py
git commit -m "feat: stabilize graphiti isolated runtime contract"
```

### Task 4: Route the real build/read smoke fully through the Graphiti-isolated backend

**Files:**
- Modify: `backend/scripts/run_real_project_graph_smoke.py`
- Modify: `backend/app/services/graph_product/build_product.py`
- Modify: `backend/app/services/graph_product/read_product.py`
- Test: `backend/tests/integration/test_real_project_graph_flow.py`

- [ ] **Step 1: Write the failing backend-selection assertion**

```python
def test_real_project_graph_flow_can_run_via_graphiti_backend():
    report = run_real_project_graph_flow(runtime_backend="graphiti")
    assert report["runtime_backend"] == "graphiti"
    assert report["statistics_ok"] is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_real_project_graph_flow.py::test_real_project_graph_flow_can_run_via_graphiti_backend -v`
Expected: FAIL because the smoke helper does not expose backend selection yet.

- [ ] **Step 3: Make the smoke helper explicitly report backend and bridge mode**

```python
def run_real_project_graph_flow(runtime_backend: str = "graph_store") -> dict:
    ...
    return {
        "runtime_backend": runtime_backend,
        "bridge_mode": "isolated",
        ...
    }
```

- [ ] **Step 4: Ensure `GraphReadProduct` is the only read path used by the smoke**

```python
read_product = GraphReadProduct(GraphQueryService(graph_store=graph_store))
stats = read_product.get_graph_statistics(result.graph_id)
```

- [ ] **Step 5: Run the smoke tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/integration/test_real_project_graph_flow.py -v`
Expected: PASS

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && GRAPH_RUNTIME_BACKEND=graphiti GRAPHITI_EXECUTION_MODE=isolated GRAPHITI_PYTHON_BIN=.venv/bin/python GRAPHITI_HELPER_SCRIPT=/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_isolated_bridge.py GRAPHITI_STATE_FILE=/tmp/mirofish-graphiti-state.json ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py`
Expected: completed summary with nonzero node/edge counts.

- [ ] **Step 6: Commit**

```bash
git add backend/scripts/run_real_project_graph_smoke.py backend/app/services/graph_product/build_product.py backend/app/services/graph_product/read_product.py backend/tests/integration/test_real_project_graph_flow.py
git commit -m "test: route real graph smoke through graphiti isolated backend"
```

### Task 5: Cut simulation runtime write-back onto the new memory runtime

**Files:**
- Modify: `backend/app/services/local_graph_memory_updater.py`
- Modify: `backend/app/services/simulation_runner.py`
- Test: `backend/tests/services/test_local_graph_memory_updater.py`
- Test: `backend/tests/integration/test_langgraph_memory_runtime.py`

- [ ] **Step 1: Write the failing simulation-memory test**

```python
def test_local_graph_memory_updater_writes_checkpoint_state():
    updater = LocalGraphMemoryUpdater(graph_id="graph_demo")
    updater.add_activity(...)
    updater.flush()
    assert updater.get_stats()["checkpoint_writes"] == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_local_graph_memory_updater.py::test_local_graph_memory_updater_writes_checkpoint_state -v`
Expected: FAIL because updater stats do not include the new runtime write path.

- [ ] **Step 3: Inject the memory runtime into the updater**

```python
class LocalGraphMemoryUpdater:
    def __init__(..., memory_runtime=None):
        self._memory_runtime = memory_runtime or build_memory_runtime(...)
```

- [ ] **Step 4: Persist a checkpoint after each flush**

```python
self._memory_runtime.save(
    graph_id=self.graph_id,
    payload={"checkpoint": f"sim-{self._total_sent}", "metadata": {"source": "simulation"}},
)
```

- [ ] **Step 5: Run runtime + updater tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_local_graph_memory_updater.py tests/integration/test_langgraph_memory_runtime.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/local_graph_memory_updater.py backend/app/services/simulation_runner.py backend/tests/services/test_local_graph_memory_updater.py backend/tests/integration/test_langgraph_memory_runtime.py
git commit -m "feat: cut simulation write-back to new memory runtime"
```

### Task 6: Add end-to-end Calvino eval plus Graphiti smoke documentation

**Files:**
- Modify: `.env.example`
- Modify: `README.md`
- Modify: `README-ZH.md`
- Create: `docs/architecture/calvino-eval-and-graphiti-native-cutover.md`

- [ ] **Step 1: Write the failing docs checklist**

```markdown
- Missing: Calvino PDF eval command
- Missing: Graphiti isolated runtime command set
- Missing: statement of what remains before full PLAN.md replacement
```

- [ ] **Step 2: Add the exact commands**

```bash
cd /Users/bowenwang/Desktop/mirofish/backend
../.tools/bin/uv run python scripts/run_calvino_graph_eval.py
GRAPH_RUNTIME_BACKEND=graphiti GRAPHITI_EXECUTION_MODE=isolated GRAPHITI_PYTHON_BIN=.venv/bin/python GRAPHITI_HELPER_SCRIPT=/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_isolated_bridge.py GRAPHITI_STATE_FILE=/tmp/mirofish-graphiti-state.json ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
```

- [ ] **Step 3: Document the remaining gaps clearly**

```markdown
Remaining before full replacement:
1. True Graphiti-native persistence/search internals behind the isolated runtime.
2. Simulation runtime fully orchestrated by LangGraph/LangMem.
3. More high-complexity quality fixtures beyond the Calvino report.
```

- [ ] **Step 4: Verify docs references**

Run: `rg -n "Calvino|GRAPHITI_EXECUTION_MODE|GRAPHITI_HELPER_SCRIPT|Remaining before full replacement" .env.example README.md README-ZH.md docs/architecture`
Expected: matching lines in all updated docs.

- [ ] **Step 5: Commit**

```bash
git add .env.example README.md README-ZH.md docs/architecture/calvino-eval-and-graphiti-native-cutover.md
git commit -m "docs: add calvino eval and graphiti cutover guide"
```

## Deferred Next Phase

After this plan completes, the next plan should narrow to:

1. Replace the isolated helper’s current compatibility internals with a true Graphiti-native persistence/search implementation.
2. Expand the high-complexity corpus with at least two more long-form relationship-dense Chinese documents.
3. Add quantitative comparison between heuristic fallback, current optimized path, and Graphiti-native path on those corpora.

## Self-Review

### Spec coverage
- “先用 Superpowers:writing Plans 出一个下一步计划”: covered by this plan document.
- “希望同时在这个新计划里写再后续的内容”: covered by `Deferred Next Phase`.
- “将这个文本作为输入进行测试和检测”: covered by Tasks 1, 2, and 6, which turn the supplied Calvino PDF into an explicit evaluation fixture and command path.

### Placeholder scan
- No `TODO`, `TBD`, or “later fill this in” placeholders remain in task steps.
- Each task includes explicit file paths, code direction, commands, and expected outcomes.

### Type consistency
- The plan keeps `GraphBuildProduct` / `GraphReadProduct` as the stable boundary.
- `GraphitiRuntimeSettings` remains the runtime config unit.
- `calvino_medardo_report` is used consistently as the fixture identifier across tasks.
