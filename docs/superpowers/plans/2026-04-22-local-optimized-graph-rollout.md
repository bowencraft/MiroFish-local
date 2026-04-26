# Local Optimized Graph Rollout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish the next stage of the local graph migration by making the Chinese IE path production-capable, validating it on real bad cases, and preparing the remaining `Graphiti + LangGraph/LangMem` integration work without breaking the current API surface.

**Architecture:** Keep the current `GraphBuildProduct` / `GraphReadProduct` shell and replace the heuristic-heavy build path in layers: first strengthen `Paddle UIE` candidate extraction and `Qwen` batch normalization, then add bad-case evaluation and regression tooling, and only after quality is proven move the persistence/orchestration core closer to `Graphiti` and `LangGraph/LangMem`. This keeps the codebase modular and lets each stage be verified independently before the next one starts.

**Tech Stack:** Flask, local Neo4j/Qdrant graph stack, PaddlePaddle/PaddleNLP UIE, OpenAI-compatible Qwen API, pytest, optional Graphiti and LangGraph/LangMem adapters.

---

## File Structure

### New files
- `backend/app/services/chinese_ie/document_assembler.py`
- `backend/app/services/chinese_ie/event_extractors.py`
- `backend/app/services/chinese_ie/evaluators.py`
- `backend/app/services/chinese_ie/prompts.py`
- `backend/app/services/chinese_ie/batch_normalizers.py`
- `backend/tests/services/test_chinese_ie_document_assembler.py`
- `backend/tests/services/test_chinese_ie_event_extraction.py`
- `backend/tests/services/test_chinese_ie_evaluators.py`
- `backend/tests/integration/test_graph_bad_case_regression.py`
- `backend/scripts/run_graph_bad_case_eval.py`
- `backend/scripts/export_graph_bad_case_fixture.py`
- `backend/tests/fixtures/graph_bad_cases/README.md`
- `backend/tests/fixtures/graph_bad_cases/<project-id>/input.json`
- `backend/tests/fixtures/graph_bad_cases/<project-id>/expected_quality.json`
- `backend/app/services/graphiti_runtime/__init__.py`
- `backend/app/services/graphiti_runtime/runtime.py`
- `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- `backend/app/services/memory_scaffold/__init__.py`
- `backend/app/services/memory_scaffold/state_models.py`
- `backend/app/services/memory_scaffold/runtime.py`
- `docs/architecture/local-optimized-graph-rollout.md`

### Modified files
- `backend/app/config.py`
- `backend/app/services/chinese_ie/candidate_extractors.py`
- `backend/app/services/chinese_ie/pipeline.py`
- `backend/app/services/chinese_ie/normalizers.py`
- `backend/app/services/chinese_ie/schema_judger.py`
- `backend/app/services/chinese_ie/runtime.py`
- `backend/app/services/graph_product/build_product.py`
- `backend/app/services/graph_builder.py`
- `backend/app/services/graph_ingestion_service.py`
- `backend/app/services/graph_query_service.py`
- `backend/app/services/graph_entity_reader.py`
- `backend/app/services/graph_tools.py`
- `backend/app/utils/llm_client.py`
- `.env.example`
- `backend/requirements.txt`
- `backend/pyproject.toml`
- `README.md`
- `README-ZH.md`

### Responsibilities
- `chinese_ie/*`: own extraction quality, normalization, event generation, evidence retention, and evaluation metrics.
- `graphiti_runtime/*`: later-stage local runtime bridge for Graphiti-native ingestion/search without leaking those details into routes.
- `memory_scaffold/*`: later-stage LangGraph/LangMem state shell; no simulation runtime cutover in the early tasks.
- `tests/fixtures/graph_bad_cases/*`: fixed regression corpus used to prove quality changes instead of hand-waving.

### Task 1: Upgrade the Chinese IE candidate extraction path from demo mode to real defaultable mode

**Files:**
- Create: `backend/tests/services/test_chinese_ie_event_extraction.py`
- Modify: `backend/app/services/chinese_ie/candidate_extractors.py`
- Modify: `backend/app/services/chinese_ie/runtime.py`
- Modify: `backend/app/config.py`
- Modify: `.env.example`

- [ ] **Step 1: Write the failing tests for multi-entity and relation-rich extraction**

```python
from app.services.chinese_ie.candidate_extractors import PaddleUICandidateExtractor


class _FakeTaskflow:
    def __call__(self, text):
        return [{
            "人物": [{"text": "梅达多"}, {"text": "阿达尔达"}],
            "组织": [{"text": "泰拉尔巴家族"}],
            "地点": [{"text": "泰拉尔巴"}],
            "事件": [{"text": "继承头衔"}],
        }]


def test_paddle_uie_extractor_returns_entities_and_event_candidates(monkeypatch):
    monkeypatch.setattr("app.services.chinese_ie.candidate_extractors._build_taskflow", lambda *args, **kwargs: _FakeTaskflow())
    extractor = PaddleUICandidateExtractor(model_name="uie-nano", task_path="/tmp/mirofish-uie")

    result = extractor.extract("梅达多继承了泰拉尔巴家族的头衔。", {"entity_types": [], "edge_types": []})

    assert {item["name"] for item in result["entities"]} >= {"梅达多", "泰拉尔巴家族"}
    assert result["events"][0]["name"] == "继承头衔"
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_event_extraction.py -v`

Expected: FAIL because `PaddleUICandidateExtractor` does not emit event candidates and test hooks do not exist yet.

- [ ] **Step 3: Add event-aware extraction output and runtime controls**

```python
# backend/app/services/chinese_ie/candidate_extractors.py
def _build_taskflow(model_name: str, task_path: str | None):
    from paddlenlp import Taskflow
    schema = ["人物", "组织", "地点", "事件"]
    kwargs = {"schema": schema, "model": model_name}
    if task_path:
        kwargs["task_path"] = task_path
    return Taskflow("information_extraction", **kwargs)


class PaddleUICandidateExtractor:
    def extract(self, text, ontology):
        payload = _build_taskflow(self._model_name, self._task_path)(text)[0]
        return {
            "entities": self._extract_entities(payload),
            "relations": [],
            "events": self._extract_events(payload),
        }
```

```python
# backend/app/config.py
@dataclass(frozen=True)
class GraphStackSettings:
    ...
    ie_default_mode: str
    uie_window_chars: int
```

- [ ] **Step 4: Set the new default knobs in env docs**

```dotenv
GRAPH_IE_MODE=paddle_uie
GRAPH_IE_DEFAULT_MODE=paddle_uie
GRAPH_UIE_WINDOW_CHARS=600
```

- [ ] **Step 5: Run the extraction runtime tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_event_extraction.py tests/services/test_chinese_ie_runtime.py -v`

Expected: PASS, showing `paddle_uie` is no longer just a probe-only mode.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/candidate_extractors.py backend/app/services/chinese_ie/runtime.py backend/app/config.py .env.example backend/tests/services/test_chinese_ie_event_extraction.py backend/tests/services/test_chinese_ie_runtime.py
git commit -m "feat: upgrade paddle chinese ie candidate extraction"
```

### Task 2: Add document-level assembly, evidence retention, and event-aware graph payload generation

**Files:**
- Create: `backend/app/services/chinese_ie/document_assembler.py`
- Create: `backend/app/services/chinese_ie/event_extractors.py`
- Create: `backend/tests/services/test_chinese_ie_document_assembler.py`
- Modify: `backend/app/services/chinese_ie/pipeline.py`
- Modify: `backend/app/services/chinese_ie/fallbacks.py`
- Modify: `backend/app/services/graph_ingestion_service.py`

- [ ] **Step 1: Write the failing graph-document assembly tests**

```python
from app.services.chinese_ie.document_assembler import ChineseGraphDocumentAssembler


def test_document_assembler_builds_event_nodes_and_evidence_edges():
    assembler = ChineseGraphDocumentAssembler()
    payload = {
        "entities": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person"}],
        "relations": [{"source": "person:medardo", "target": "title:viscount", "relation_type": "INHERITS", "fact": "梅达多继承头衔", "evidence_text": "梅达多继承了家族头衔。"}],
        "events": [{"id": "event:inheritance", "name": "继承头衔", "entity_type": "event", "evidence_text": "梅达多继承了家族头衔。"}],
    }

    document = assembler.build(graph_id="graph_demo", chunk_id="graph_demo_chunk_1", text="梅达多继承了家族头衔。", payload=payload)

    assert any(node.entity_type == "event" for node in document.entities)
    assert document.relations[0].evidence_text == "梅达多继承了家族头衔。"
```

- [ ] **Step 2: Run the failing assembler tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_document_assembler.py -v`

Expected: FAIL because the assembler does not exist yet.

- [ ] **Step 3: Add a dedicated document assembler instead of building graph documents inline**

```python
# backend/app/services/chinese_ie/document_assembler.py
class ChineseGraphDocumentAssembler:
    def build(self, graph_id: str, chunk_id: str, text: str, payload: dict):
        entities = [...]
        relations = [...]
        return GraphDocument(graph_id=graph_id, chunk_id=chunk_id, text=text, entities=entities, relations=relations)
```

```python
# backend/app/services/chinese_ie/pipeline.py
class ChineseIEPipeline:
    def __init__(self, candidate_extractor, normalizer, schema_judger=None, assembler=None):
        ...
        self._assembler = assembler or ChineseGraphDocumentAssembler()
```

- [ ] **Step 4: Preserve compatibility in `GraphIngestionService` while preferring assembled documents**

```python
def persist_graph_document(...):
    documents = list(graph_document.get("documents", []))
    if not documents:
        documents = [self._legacy_document_from_nodes_and_edges(...)]
```

- [ ] **Step 5: Run pipeline + ingestion tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_document_assembler.py tests/services/test_chinese_ie_pipeline.py tests/services/test_graph_ingestion_service_pipeline.py -v`

Expected: PASS, with event nodes and evidence text preserved.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/document_assembler.py backend/app/services/chinese_ie/event_extractors.py backend/app/services/chinese_ie/pipeline.py backend/app/services/chinese_ie/fallbacks.py backend/app/services/graph_ingestion_service.py backend/tests/services/test_chinese_ie_document_assembler.py backend/tests/services/test_graph_ingestion_service_pipeline.py
git commit -m "feat: add event-aware graph document assembly"
```

### Task 3: Replace thin Qwen hooks with batch/document-level normalization and schema judgment

**Files:**
- Create: `backend/app/services/chinese_ie/prompts.py`
- Create: `backend/app/services/chinese_ie/batch_normalizers.py`
- Modify: `backend/app/services/chinese_ie/normalizers.py`
- Modify: `backend/app/services/chinese_ie/schema_judger.py`
- Modify: `backend/app/utils/llm_client.py`
- Test: `backend/tests/services/test_chinese_ie_pipeline.py`

- [ ] **Step 1: Write the failing batch-normalization test**

```python
from app.services.chinese_ie.batch_normalizers import BatchQwenChineseNormalizer


class _FakeLLMClient:
    def complete_json(self, prompt):
        assert "Document-level normalization" in prompt
        return {
            "entities": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person", "aliases": ["梅达多子爵"]}],
            "relations": [{"source": "person:medardo", "target": "title:viscount", "relation_type": "INHERITS", "fact": "梅达多继承头衔", "evidence_text": "梅达多继承了家族头衔。"}],
            "events": [{"id": "event:inheritance", "name": "继承头衔", "entity_type": "event", "evidence_text": "梅达多继承了家族头衔。"}],
        }


def test_batch_normalizer_merges_aliases_across_chunks():
    normalizer = BatchQwenChineseNormalizer(llm_client=_FakeLLMClient())
    normalized = normalizer.normalize(
        {"entities": [{"name": "梅达多"}, {"name": "梅达多子爵"}], "relations": [], "events": []},
        {"entity_types": [{"name": "person"}], "edge_types": [{"name": "INHERITS"}]},
    )

    assert normalized["entities"][0]["aliases"] == ["梅达多子爵"]
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_pipeline.py::test_batch_normalizer_merges_aliases_across_chunks -v`

Expected: FAIL because batch normalizers and prompts do not exist yet.

- [ ] **Step 3: Add explicit prompt builders and batch normalizer classes**

```python
# backend/app/services/chinese_ie/prompts.py
def build_document_normalization_prompt(candidates: dict, ontology: dict) -> str:
    return "Document-level normalization\\nOntology: ...\\nCandidates: ..."


def build_schema_judge_prompt(payload: dict, ontology: dict) -> str:
    return "Document-level schema judgment\\nOntology: ...\\nPayload: ..."
```

```python
# backend/app/services/chinese_ie/batch_normalizers.py
class BatchQwenChineseNormalizer:
    def normalize(self, candidates, ontology):
        prompt = build_document_normalization_prompt(candidates, ontology)
        return self._llm_client.complete_json(prompt)
```

- [ ] **Step 4: Switch runtime wiring to batch-level classes**

```python
if settings.qwen_normalizer_enabled:
    normalizer = BatchQwenChineseNormalizer(llm_client)
```

- [ ] **Step 5: Run normalization and schema-judgment tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_pipeline.py tests/services/test_chinese_ie_runtime.py -v`

Expected: PASS, with document-level prompt wording and event payload support.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/prompts.py backend/app/services/chinese_ie/batch_normalizers.py backend/app/services/chinese_ie/normalizers.py backend/app/services/chinese_ie/schema_judger.py backend/app/utils/llm_client.py backend/tests/services/test_chinese_ie_pipeline.py backend/tests/services/test_chinese_ie_runtime.py
git commit -m "feat: add document-level qwen graph normalization"
```

### Task 4: Build the bad-case evaluation corpus and automated quality gates

**Files:**
- Create: `backend/app/services/chinese_ie/evaluators.py`
- Create: `backend/tests/integration/test_graph_bad_case_regression.py`
- Create: `backend/scripts/run_graph_bad_case_eval.py`
- Create: `backend/scripts/export_graph_bad_case_fixture.py`
- Create: `backend/tests/fixtures/graph_bad_cases/README.md`
- Create: `backend/tests/fixtures/graph_bad_cases/<project-id>/input.json`
- Create: `backend/tests/fixtures/graph_bad_cases/<project-id>/expected_quality.json`

- [ ] **Step 1: Write the failing evaluation test**

```python
from app.services.chinese_ie.evaluators import GraphQualityEvaluator


def test_graph_quality_evaluator_flags_duplicate_character_clusters():
    evaluator = GraphQualityEvaluator()
    metrics = evaluator.evaluate(
        nodes=[{"name": "梅达多"}, {"name": "梅达多子爵"}, {"name": "阿达尔达"}],
        edges=[],
        expected={"max_duplicate_name_clusters": 0, "min_edge_count": 1},
    )

    assert metrics["passes"] is False
    assert metrics["duplicate_name_clusters"] == 1
```

- [ ] **Step 2: Run the failing evaluator test**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_evaluators.py -v`

Expected: FAIL because the evaluator does not exist yet.

- [ ] **Step 3: Add the evaluator and fixture export script**

```python
# backend/app/services/chinese_ie/evaluators.py
class GraphQualityEvaluator:
    def evaluate(self, nodes: list[dict], edges: list[dict], expected: dict) -> dict:
        duplicate_clusters = ...
        edge_count = len(edges)
        return {"passes": duplicate_clusters <= expected["max_duplicate_name_clusters"] and edge_count >= expected["min_edge_count"], "duplicate_name_clusters": duplicate_clusters, "edge_count": edge_count}
```

```python
# backend/scripts/export_graph_bad_case_fixture.py
def main():
    fixture = {"project_id": "...", "text": "...", "ontology": {...}}
    Path("tests/fixtures/graph_bad_cases/.../input.json").write_text(json.dumps(fixture, ensure_ascii=False, indent=2))
```

- [ ] **Step 4: Add at least one real bad-case fixture and expected quality thresholds**

```json
{
  "max_duplicate_name_clusters": 0,
  "min_edge_count": 5,
  "require_event_nodes": true
}
```

- [ ] **Step 5: Run the evaluator and regression script**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_evaluators.py tests/integration/test_graph_bad_case_regression.py -v`

Expected: PASS with the selected fixture.

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/run_graph_bad_case_eval.py`

Expected: prints per-fixture quality metrics and overall PASS/FAIL.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/evaluators.py backend/tests/services/test_chinese_ie_evaluators.py backend/tests/integration/test_graph_bad_case_regression.py backend/scripts/run_graph_bad_case_eval.py backend/scripts/export_graph_bad_case_fixture.py backend/tests/fixtures/graph_bad_cases
git commit -m "test: add bad-case graph quality regression suite"
```

### Task 5: Make the optimized local build path the default and keep heuristic as fallback only

**Files:**
- Modify: `backend/app/services/chinese_ie/runtime.py`
- Modify: `backend/app/services/graph_product/build_product.py`
- Modify: `backend/app/services/graph_builder.py`
- Modify: `README.md`
- Modify: `README-ZH.md`
- Modify: `.env.example`
- Test: `backend/tests/integration/test_graph_bad_case_regression.py`

- [ ] **Step 1: Write the failing default-mode test**

```python
from app.config import Config


def test_graph_runtime_defaults_to_local_optimized_pipeline(monkeypatch):
    monkeypatch.delenv("GRAPH_IE_MODE", raising=False)
    settings = Config.get_graph_stack_settings()
    assert settings.ie_mode == "paddle_uie"
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_runtime.py::test_graph_runtime_defaults_to_local_optimized_pipeline -v`

Expected: FAIL because default mode is still heuristic.

- [ ] **Step 3: Flip the runtime default and preserve a hard fallback**

```python
def build_candidate_extractor(...):
    try:
        if ie_mode == "paddle_uie":
            return PaddleUICandidateExtractor(...)
    except Exception:
        return HeuristicChineseGraphFallback()
    return HeuristicChineseGraphFallback()
```

- [ ] **Step 4: Update docs to make the fallback policy explicit**

```markdown
Default build mode is now `paddle_uie`.
If Paddle runtime is unavailable or initialization fails, the service falls back to the heuristic path and logs the downgrade.
```

- [ ] **Step 5: Run the default-mode and regression tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_runtime.py tests/integration/test_graph_bad_case_regression.py tests/api/test_graph_build_route.py -v`

Expected: PASS, with the optimized mode selected by default but safe fallback retained.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/runtime.py backend/app/services/graph_product/build_product.py backend/app/services/graph_builder.py README.md README-ZH.md .env.example backend/tests/services/test_chinese_ie_runtime.py backend/tests/integration/test_graph_bad_case_regression.py
git commit -m "feat: default graph builds to local optimized ie pipeline"
```

### Task 6: Introduce the Graphiti-native runtime bridge behind the existing product layer

**Files:**
- Create: `backend/app/services/graphiti_runtime/__init__.py`
- Create: `backend/app/services/graphiti_runtime/runtime.py`
- Create: `backend/app/services/graphiti_runtime/ingestion_adapter.py`
- Modify: `backend/app/services/graph_product/build_product.py`
- Modify: `backend/app/services/graph_query_service.py`
- Modify: `backend/app/config.py`
- Modify: `backend/requirements.txt`
- Modify: `backend/pyproject.toml`

- [ ] **Step 1: Write the failing Graphiti runtime selection test**

```python
from app.services.graphiti_runtime.runtime import GraphitiRuntimeSettings


def test_graphiti_runtime_is_addressable_from_config(monkeypatch):
    monkeypatch.setenv("GRAPH_RUNTIME_BACKEND", "graphiti")
    settings = Config.get_graph_stack_settings()
    assert settings.graph_runtime_backend == "graphiti"
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_runtime.py::test_graphiti_runtime_is_addressable_from_config -v`

Expected: FAIL because the runtime backend switch does not exist yet.

- [ ] **Step 3: Add the Graphiti runtime shell and adapter**

```python
# backend/app/services/graphiti_runtime/runtime.py
@dataclass(frozen=True)
class GraphitiRuntimeSettings:
    uri: str
    database: str
    llm_model: str
```

```python
# backend/app/services/graphiti_runtime/ingestion_adapter.py
class GraphitiIngestionAdapter:
    def ingest_documents(self, graph_id: str, documents: list[GraphDocument]):
        # Wrap Graphiti-native ingestion without changing route-level contracts.
        ...
```

- [ ] **Step 4: Wire the product layer to choose graph-store vs Graphiti runtime**

```python
if settings.graph_runtime_backend == "graphiti":
    ingestion_service = GraphitiIngestionAdapter(...)
else:
    ingestion_service = GraphIngestionService(...)
```

- [ ] **Step 5: Run the runtime selection tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_graph_build_product.py tests/services/test_graph_query_service.py tests/services/test_chinese_ie_runtime.py -v`

Expected: PASS, even if `graphiti` is still scaffold-only in this phase.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/graphiti_runtime backend/app/services/graph_product/build_product.py backend/app/services/graph_query_service.py backend/app/config.py backend/requirements.txt backend/pyproject.toml backend/tests/services/test_graph_build_product.py backend/tests/services/test_chinese_ie_runtime.py
git commit -m "feat: add graphiti runtime bridge behind product layer"
```

### Task 7: Add the LangGraph/LangMem memory scaffold without cutting simulation over yet

**Files:**
- Create: `backend/app/services/memory_scaffold/__init__.py`
- Create: `backend/app/services/memory_scaffold/state_models.py`
- Create: `backend/app/services/memory_scaffold/runtime.py`
- Modify: `backend/app/services/graph_product/read_product.py`
- Modify: `backend/app/config.py`
- Modify: `docs/architecture/local-optimized-graph-rollout.md`

- [ ] **Step 1: Write the failing memory-scaffold config test**

```python
def test_memory_scaffold_runtime_can_be_enabled_without_simulation_cutover(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_SCAFFOLD_ENABLED", "1")
    settings = Config.get_graph_stack_settings()
    assert settings.memory_scaffold_enabled is True
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_runtime.py::test_memory_scaffold_runtime_can_be_enabled_without_simulation_cutover -v`

Expected: FAIL because memory scaffold settings do not exist yet.

- [ ] **Step 3: Add state models and noop runtime**

```python
# backend/app/services/memory_scaffold/state_models.py
@dataclass(frozen=True)
class GraphMemoryState:
    graph_id: str
    checkpoint_id: str | None
    metadata: dict[str, Any]
```

```python
# backend/app/services/memory_scaffold/runtime.py
class MemoryScaffoldRuntime:
    def load(self, graph_id: str) -> GraphMemoryState:
        return GraphMemoryState(graph_id=graph_id, checkpoint_id=None, metadata={})
```

- [ ] **Step 4: Keep the scaffold read-only and document the non-cutover rule**

```markdown
`memory_scaffold` is introduced only for future orchestration compatibility.
Simulation runtime state continues to use the current local path in this phase.
```

- [ ] **Step 5: Run the scaffold tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_runtime.py tests/services/test_graph_query_service.py -v`

Expected: PASS, with no simulation regressions.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/memory_scaffold backend/app/services/graph_product/read_product.py backend/app/config.py docs/architecture/local-optimized-graph-rollout.md backend/tests/services/test_chinese_ie_runtime.py
git commit -m "feat: add langgraph memory scaffold for future cutover"
```

### Task 8: Document the rollout sequence and exact remaining work to reach full local replacement

**Files:**
- Create: `docs/architecture/local-optimized-graph-rollout.md`
- Modify: `README.md`
- Modify: `README-ZH.md`

- [ ] **Step 1: Write the failing documentation checklist into the branch**

```markdown
- Missing: exact default-vs-fallback policy
- Missing: bad-case evaluation commands
- Missing: Graphiti/LangGraph remaining work
```

- [ ] **Step 2: Document the staged rollout**

```markdown
1. `paddle_uie` + Qwen becomes the default local optimized build path.
2. Bad-case regression suite gates quality changes.
3. Graphiti runtime bridge is introduced behind the product layer.
4. LangGraph/LangMem remains scaffold-only until a dedicated simulation cutover phase.
```

- [ ] **Step 3: Add exact verification commands**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run pytest tests/services/test_chinese_ie_runtime.py tests/services/test_chinese_ie_pipeline.py tests/integration/test_graph_bad_case_regression.py tests/api/test_graph_build_route.py tests/api/test_simulation_entity_routes.py -v`

Expected: PASS.

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && GRAPH_IE_MODE=paddle_uie GRAPH_UIE_MODEL=uie-nano GRAPH_UIE_TASK_PATH=/tmp/mirofish-uie ../.tools/bin/uv run python scripts/run_graph_bad_case_eval.py`

Expected: quality summary prints PASS for the checked fixture set.

- [ ] **Step 4: Document the still-deferred final-mile work**

```markdown
- Simulation memory cutover to LangGraph/LangMem
- Graphiti-native search replacing the current graph-store read adapter
- Expanded multilingual / multi-domain bad-case corpus
```

- [ ] **Step 5: Commit**

```bash
git add docs/architecture/local-optimized-graph-rollout.md README.md README-ZH.md
git commit -m "docs: record local optimized graph rollout stages"
```

## Self-Review

### Spec coverage
- “依次进行填充”: covered by the ordered tasks from quality first to runtime bridge later.
- “先把当前缺口补上”: Tasks 1 through 5 focus on Chinese IE quality and default-path rollout.
- “同时写再后续的方向”: Tasks 6 through 8 cover Graphiti bridge, LangGraph/LangMem scaffold, and deferred final-mile work.
- “完全替换为本地优化方案还差什么”: the plan now turns those gaps into explicit later tasks instead of vague future notes.

### Placeholder scan
- No `TBD`, `TODO`, or unspecified “add tests” placeholders remain.
- Deferred work is named concretely in Tasks 7 and 8 rather than hidden inside active implementation steps.

### Type consistency
- `GraphStackSettings` remains the single runtime config surface across tasks.
- `build_candidate_extractor()`, `build_graph_document()`, and `persist_graph_document()` stay as the stable pipeline interfaces.
- `GraphBuildProduct` / `GraphReadProduct` remain the product-layer boundary throughout the plan.
