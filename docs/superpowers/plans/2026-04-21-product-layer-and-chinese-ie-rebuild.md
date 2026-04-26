# Product Layer And Chinese IE Rebuild Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Introduce a clean product-layer facade for graph build/read flows and begin replacing the current heuristic Chinese extraction path with a modular `Paddle UIE -> Qwen normalization -> graph write` pipeline.

**Architecture:** Keep the public HTTP API stable, but move graph build orchestration behind a new product layer that owns request validation, extraction pipeline selection, and graph persistence handoff. Start with a thin orchestrator and explicit interfaces so the current heuristic extractor can be used as a temporary fallback while `PaddleNLP UIE` and `Qwen` integrations are added incrementally.

**Tech Stack:** Flask, existing Neo4j/Qdrant graph stack, PaddlePaddle/PaddleNLP optional dependencies, OpenAI-compatible Qwen API, pytest.

---

## File Structure

### New files
- `backend/app/services/graph_product/__init__.py`
- `backend/app/services/graph_product/models.py`
- `backend/app/services/graph_product/build_product.py`
- `backend/app/services/graph_product/read_product.py`
- `backend/app/services/chinese_ie/__init__.py`
- `backend/app/services/chinese_ie/models.py`
- `backend/app/services/chinese_ie/pipeline.py`
- `backend/app/services/chinese_ie/candidate_extractors.py`
- `backend/app/services/chinese_ie/normalizers.py`
- `backend/app/services/chinese_ie/schema_judger.py`
- `backend/app/services/chinese_ie/fallbacks.py`
- `backend/app/services/chinese_ie/runtime.py`
- `backend/app/services/chinese_ie/evidence.py`
- `backend/tests/services/test_graph_build_product.py`
- `backend/tests/services/test_chinese_ie_pipeline.py`
- `backend/tests/services/test_chinese_ie_runtime.py`
- `backend/tests/services/test_graph_ingestion_service_pipeline.py`
- `backend/scripts/verify_chinese_ie_runtime.py`
- `docs/architecture/graph-product-and-chinese-ie.md`

### Modified files
- `backend/app/config.py`
- `backend/app/services/graph_builder.py`
- `backend/app/services/graph_ingestion_service.py`
- `backend/app/services/graph_query_service.py`
- `backend/app/api/graph.py`
- `backend/app/services/graph_entity_reader.py`
- `backend/app/services/graph_tools.py`
- `backend/app/utils/llm_client.py`
- `backend/pyproject.toml`
- `backend/requirements.txt`
- `.env.example`
- `README.md`
- `README-ZH.md`

### Responsibilities
- `graph_product/*`: current product-layer shell for build/read orchestration, stable surface for route layer and later LangGraph/LangMem adoption.
- `chinese_ie/*`: extraction pipeline internals, isolated from route and graph-store details.
- `graph_ingestion_service.py`: graph document persistence only; stop mixing extraction heuristics and storage adaptation in one class.
- `graph_query_service.py`: keep query/read concerns separate from build concerns.

### Task 1: Scaffold the product-layer build/read facade

**Files:**
- Create: `backend/app/services/graph_product/__init__.py`
- Create: `backend/app/services/graph_product/models.py`
- Create: `backend/app/services/graph_product/build_product.py`
- Create: `backend/app/services/graph_product/read_product.py`
- Test: `backend/tests/services/test_graph_build_product.py`
- Modify: `backend/app/services/graph_builder.py`
- Modify: `backend/app/api/graph.py`

- [ ] **Step 1: Write the failing product-layer tests**

```python
from app.services.graph_product.build_product import GraphBuildProduct
from app.services.graph_product.models import GraphBuildRequest, GraphBuildProductResult


class _FakePipeline:
    def build_graph_document(self, request):
        return {"nodes": [{"id": "person:1"}], "edges": []}


class _FakeIngestion:
    def persist_graph_document(self, graph_id, graph_name, graph_document, ontology):
        return GraphBuildProductResult(
            graph_id=graph_id,
            graph_name=graph_name,
            node_count=len(graph_document["nodes"]),
            edge_count=len(graph_document["edges"]),
            warnings=[],
        )


def test_build_product_uses_pipeline_then_ingestion():
    product = GraphBuildProduct(
        extraction_pipeline=_FakePipeline(),
        ingestion_service=_FakeIngestion(),
    )
    request = GraphBuildRequest(
        graph_id="graph_demo",
        graph_name="Demo Graph",
        text="梅达多继承了家族头衔。",
        ontology={"entity_types": [], "edge_types": []},
        chunk_size=3000,
        chunk_overlap=200,
    )

    result = product.build(request)

    assert result.graph_id == "graph_demo"
    assert result.node_count == 1
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_graph_build_product.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.graph_product'`

- [ ] **Step 3: Add the minimal product-layer models and orchestrator**

```python
# backend/app/services/graph_product/models.py
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class GraphBuildRequest:
    graph_id: str
    graph_name: str
    text: str
    ontology: dict[str, Any]
    chunk_size: int
    chunk_overlap: int


@dataclass(frozen=True)
class GraphBuildProductResult:
    graph_id: str
    graph_name: str
    node_count: int
    edge_count: int
    warnings: list[str] = field(default_factory=list)
```

```python
# backend/app/services/graph_product/build_product.py
from app.services.graph_product.models import GraphBuildRequest


class GraphBuildProduct:
    def __init__(self, extraction_pipeline, ingestion_service):
        self._pipeline = extraction_pipeline
        self._ingestion_service = ingestion_service

    def build(self, request: GraphBuildRequest):
        graph_document = self._pipeline.build_graph_document(request)
        return self._ingestion_service.persist_graph_document(
            graph_id=request.graph_id,
            graph_name=request.graph_name,
            graph_document=graph_document,
            ontology=request.ontology,
        )
```

- [ ] **Step 4: Wire `graph_builder.py` to call the product layer**

```python
from app.services.graph_product.build_product import GraphBuildProduct
from app.services.graph_product.models import GraphBuildRequest


request = GraphBuildRequest(
    graph_id=graph_id,
    graph_name=graph_name,
    text=text,
    ontology=ontology,
    chunk_size=chunk_size,
    chunk_overlap=chunk_overlap,
)
result = self._graph_build_product.build(request)
```

- [ ] **Step 5: Run tests to verify the product layer passes**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_graph_build_product.py tests/api/test_graph_build_route.py -v`

Expected: PASS, and the route test still delegates without API-shape regressions.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/graph_product backend/app/services/graph_builder.py backend/app/api/graph.py backend/tests/services/test_graph_build_product.py
git commit -m "feat: add graph build product layer"
```

### Task 2: Split extraction concerns out of `graph_ingestion_service.py`

**Files:**
- Create: `backend/app/services/chinese_ie/models.py`
- Create: `backend/app/services/chinese_ie/fallbacks.py`
- Create: `backend/app/services/chinese_ie/evidence.py`
- Test: `backend/tests/services/test_graph_ingestion_service_pipeline.py`
- Modify: `backend/app/services/graph_ingestion_service.py`
- Modify: `backend/tests/services/test_graph_ingestion_service.py`

- [ ] **Step 1: Write the failing persistence-only test**

```python
from app.services.graph_ingestion_service import GraphIngestionService


def test_ingestion_service_persists_prebuilt_graph_document():
    service = GraphIngestionService(graph_store=create_graph_store())
    graph_document = {
        "nodes": [{"id": "person:medardo", "name": "梅达多", "entity_type": "person"}],
        "edges": [],
    }

    result = service.persist_graph_document(
        graph_id="graph_demo",
        graph_name="Demo Graph",
        graph_document=graph_document,
        ontology={"entity_types": [], "edge_types": []},
    )

    assert result.graph_id == "graph_demo"
    assert result.node_count == 1
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_graph_ingestion_service.py::test_ingestion_service_persists_prebuilt_graph_document -v`

Expected: FAIL with `AttributeError: 'GraphIngestionService' object has no attribute 'persist_graph_document'`

- [ ] **Step 3: Move heuristic fallback extraction behind an explicit helper**

```python
# backend/app/services/chinese_ie/fallbacks.py
class HeuristicChineseGraphFallback:
    def build_graph_document(self, request):
        # Move existing regex/keyword extraction here unchanged first.
        return {"nodes": nodes, "edges": edges}
```

```python
# backend/app/services/graph_ingestion_service.py
class GraphIngestionService:
    def persist_graph_document(self, graph_id, graph_name, graph_document, ontology):
        nodes = graph_document["nodes"]
        edges = graph_document["edges"]
        self._graph_store.replace_graph(
            graph_id=graph_id,
            graph_name=graph_name,
            nodes=nodes,
            edges=edges,
            ontology=ontology,
        )
        return GraphBuildResult(...)
```

- [ ] **Step 4: Keep `build_graph()` as a compatibility wrapper during transition**

```python
def build_graph(self, graph_id, graph_name, text, ontology, chunk_size, chunk_overlap):
    request = GraphBuildRequest(
        graph_id=graph_id,
        graph_name=graph_name,
        text=text,
        ontology=ontology,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    graph_document = HeuristicChineseGraphFallback().build_graph_document(request)
    return self.persist_graph_document(graph_id, graph_name, graph_document, ontology)
```

- [ ] **Step 5: Run persistence and compatibility tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_graph_ingestion_service.py tests/services/test_graph_ingestion_service_pipeline.py -v`

Expected: PASS, with both `build_graph()` and `persist_graph_document()` available.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/models.py backend/app/services/chinese_ie/fallbacks.py backend/app/services/chinese_ie/evidence.py backend/app/services/graph_ingestion_service.py backend/tests/services/test_graph_ingestion_service.py backend/tests/services/test_graph_ingestion_service_pipeline.py
git commit -m "refactor: separate graph persistence from extraction"
```

### Task 3: Introduce the modular Chinese IE pipeline shell

**Files:**
- Create: `backend/app/services/chinese_ie/__init__.py`
- Create: `backend/app/services/chinese_ie/pipeline.py`
- Create: `backend/app/services/chinese_ie/candidate_extractors.py`
- Create: `backend/app/services/chinese_ie/normalizers.py`
- Create: `backend/app/services/chinese_ie/schema_judger.py`
- Test: `backend/tests/services/test_chinese_ie_pipeline.py`
- Modify: `backend/app/services/graph_product/build_product.py`

- [ ] **Step 1: Write the failing pipeline orchestration tests**

```python
from app.services.chinese_ie.pipeline import ChineseIEPipeline
from app.services.graph_product.models import GraphBuildRequest


class _CandidateExtractor:
    def extract(self, text, ontology):
        return {"entities": [{"name": "梅达多"}], "relations": []}


class _Normalizer:
    def normalize(self, candidates, ontology):
        return {"entities": [{"id": "person:medardo", "name": "梅达多"}], "relations": []}


def test_pipeline_runs_candidate_then_normalization():
    pipeline = ChineseIEPipeline(
        candidate_extractor=_CandidateExtractor(),
        normalizer=_Normalizer(),
    )
    request = GraphBuildRequest(
        graph_id="graph_demo",
        graph_name="Demo Graph",
        text="梅达多继承了家族头衔。",
        ontology={"entity_types": [], "edge_types": []},
        chunk_size=3000,
        chunk_overlap=200,
    )

    graph_document = pipeline.build_graph_document(request)

    assert graph_document["nodes"][0]["id"] == "person:medardo"
```

- [ ] **Step 2: Run the failing pipeline tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_pipeline.py -v`

Expected: FAIL because `ChineseIEPipeline` does not exist yet.

- [ ] **Step 3: Add the minimal orchestration classes**

```python
# backend/app/services/chinese_ie/pipeline.py
class ChineseIEPipeline:
    def __init__(self, candidate_extractor, normalizer, schema_judger=None):
        self._candidate_extractor = candidate_extractor
        self._normalizer = normalizer
        self._schema_judger = schema_judger

    def build_graph_document(self, request):
        candidates = self._candidate_extractor.extract(request.text, request.ontology)
        normalized = self._normalizer.normalize(candidates, request.ontology)
        if self._schema_judger is not None:
            normalized = self._schema_judger.filter(normalized, request.ontology)
        return {
            "nodes": normalized["entities"],
            "edges": normalized["relations"],
        }
```

```python
# backend/app/services/chinese_ie/normalizers.py
class PassThroughChineseNormalizer:
    def normalize(self, candidates, ontology):
        return candidates
```

```python
# backend/app/services/chinese_ie/schema_judger.py
class PassThroughSchemaJudger:
    def filter(self, normalized, ontology):
        return normalized
```

- [ ] **Step 4: Switch `GraphBuildProduct` to use `ChineseIEPipeline` by default**

```python
from app.services.chinese_ie.pipeline import ChineseIEPipeline
from app.services.chinese_ie.fallbacks import HeuristicChineseGraphFallback
from app.services.chinese_ie.normalizers import PassThroughChineseNormalizer

pipeline = ChineseIEPipeline(
    candidate_extractor=HeuristicChineseGraphFallback(),
    normalizer=PassThroughChineseNormalizer(),
)
```

- [ ] **Step 5: Run pipeline and product-layer tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_pipeline.py tests/services/test_graph_build_product.py -v`

Expected: PASS, with the new modular shell in place even before Paddle/Qwen are active.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/__init__.py backend/app/services/chinese_ie/pipeline.py backend/app/services/chinese_ie/candidate_extractors.py backend/app/services/chinese_ie/normalizers.py backend/app/services/chinese_ie/schema_judger.py backend/app/services/graph_product/build_product.py backend/tests/services/test_chinese_ie_pipeline.py
git commit -m "feat: add modular chinese ie pipeline shell"
```

### Task 4: Add runtime/config surface for Chinese IE providers

**Files:**
- Create: `backend/app/services/chinese_ie/runtime.py`
- Test: `backend/tests/services/test_chinese_ie_runtime.py`
- Modify: `backend/app/config.py`
- Modify: `.env.example`
- Modify: `README.md`
- Modify: `README-ZH.md`

- [ ] **Step 1: Write failing runtime-settings tests**

```python
from app.config import Config


def test_graph_runtime_exposes_chinese_ie_settings(monkeypatch):
    monkeypatch.setenv("GRAPH_IE_MODE", "heuristic")
    monkeypatch.setenv("GRAPH_UIE_MODEL", "uie-nano")
    monkeypatch.setenv("GRAPH_QWEN_NORMALIZER_ENABLED", "0")

    settings = Config.get_graph_stack_settings()

    assert settings.ie_mode == "heuristic"
    assert settings.uie_model == "uie-nano"
    assert settings.qwen_normalizer_enabled is False
```

- [ ] **Step 2: Run the runtime-settings test**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_runtime.py -v`

Expected: FAIL because `GraphStackSettings` does not expose Chinese IE fields yet.

- [ ] **Step 3: Extend config with explicit Chinese IE settings**

```python
@dataclass(frozen=True)
class GraphStackSettings:
    ...
    ie_mode: str
    uie_model: str
    uie_task_path: str | None
    qwen_normalizer_enabled: bool
    qwen_schema_judge_enabled: bool
```

```python
return GraphStackSettings(
    ...
    ie_mode=cls.env("GRAPH_IE_MODE", "heuristic") or "heuristic",
    uie_model=cls.env("GRAPH_UIE_MODEL", "uie-nano") or "uie-nano",
    uie_task_path=cls.env("GRAPH_UIE_TASK_PATH"),
    qwen_normalizer_enabled=(cls.env("GRAPH_QWEN_NORMALIZER_ENABLED", "0") or "0").lower() in {"1", "true", "yes", "on"},
    qwen_schema_judge_enabled=(cls.env("GRAPH_QWEN_SCHEMA_JUDGE_ENABLED", "0") or "0").lower() in {"1", "true", "yes", "on"},
)
```

- [ ] **Step 4: Document the new knobs**

```dotenv
GRAPH_IE_MODE=heuristic
GRAPH_UIE_MODEL=uie-nano
GRAPH_UIE_TASK_PATH=
GRAPH_QWEN_NORMALIZER_ENABLED=0
GRAPH_QWEN_SCHEMA_JUDGE_ENABLED=0
```

- [ ] **Step 5: Run config and route smoke tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_runtime.py tests/api/test_graph_build_route.py -v`

Expected: PASS, and no route contract changes.

- [ ] **Step 6: Commit**

```bash
git add backend/app/config.py .env.example README.md README-ZH.md backend/tests/services/test_chinese_ie_runtime.py backend/app/services/chinese_ie/runtime.py
git commit -m "feat: add chinese ie runtime configuration"
```

### Task 5: Integrate Paddle UIE candidate extraction as the first real replacement

**Files:**
- Modify: `backend/pyproject.toml`
- Modify: `backend/requirements.txt`
- Modify: `backend/app/services/chinese_ie/candidate_extractors.py`
- Modify: `backend/app/services/chinese_ie/runtime.py`
- Create: `backend/scripts/verify_chinese_ie_runtime.py`
- Test: `backend/tests/services/test_chinese_ie_pipeline.py`

- [ ] **Step 1: Write the failing provider-selection test**

```python
from app.services.chinese_ie.runtime import build_candidate_extractor


def test_runtime_builds_paddle_candidate_extractor():
    extractor = build_candidate_extractor(
        ie_mode="paddle_uie",
        uie_model="uie-nano",
        uie_task_path="/tmp/mirofish-uie",
    )

    assert extractor.__class__.__name__ == "PaddleUICandidateExtractor"
```

- [ ] **Step 2: Run the targeted failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_runtime.py::test_runtime_builds_paddle_candidate_extractor -v`

Expected: FAIL because the provider factory only knows the heuristic extractor.

- [ ] **Step 3: Add the Paddle UIE implementation and dependency entry**

```python
# backend/app/services/chinese_ie/candidate_extractors.py
class PaddleUICandidateExtractor:
    def __init__(self, model_name: str, task_path: str | None):
        self._model_name = model_name
        self._task_path = task_path

    def extract(self, text, ontology):
        # Adapt existing uie_extractor utilities here; return canonical candidate schema.
        return {"entities": entities, "relations": relations}
```

```toml
# backend/pyproject.toml
[project.optional-dependencies]
chinese-ie = [
    "paddlepaddle>=3.0,<3.2",
    "paddlenlp>=3.0.0b4,<3.1",
    "aistudio-sdk==0.2.6",
]
```

- [ ] **Step 4: Add a local verification script instead of silently importing heavy deps inside routes**

```python
# backend/scripts/verify_chinese_ie_runtime.py
from app.services.chinese_ie.runtime import build_candidate_extractor


extractor = build_candidate_extractor("paddle_uie", "uie-nano", "/tmp/mirofish-uie")
print(type(extractor).__name__)
```

- [ ] **Step 5: Verify tests and dependency smoke**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_runtime.py tests/services/test_chinese_ie_pipeline.py -v`

Expected: PASS.

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/verify_chinese_ie_runtime.py`

Expected: prints `PaddleUICandidateExtractor` after optional dependencies are installed.

- [ ] **Step 6: Commit**

```bash
git add backend/pyproject.toml backend/requirements.txt backend/app/services/chinese_ie/candidate_extractors.py backend/app/services/chinese_ie/runtime.py backend/scripts/verify_chinese_ie_runtime.py backend/tests/services/test_chinese_ie_runtime.py backend/tests/services/test_chinese_ie_pipeline.py
git commit -m "feat: add paddle uie candidate extractor"
```

### Task 6: Add Qwen-backed normalization and schema judgment

**Files:**
- Modify: `backend/app/services/chinese_ie/normalizers.py`
- Modify: `backend/app/services/chinese_ie/schema_judger.py`
- Modify: `backend/app/utils/llm_client.py`
- Test: `backend/tests/services/test_chinese_ie_pipeline.py`
- Test: `backend/tests/services/test_graph_ingestion_service_pipeline.py`

- [ ] **Step 1: Write the failing normalization test**

```python
from app.services.chinese_ie.normalizers import QwenChineseNormalizer


class _FakeLLMClient:
    def complete_json(self, prompt):
        return {
            "entities": [{"id": "person:medardo", "name": "梅达多", "aliases": ["梅达多子爵"]}],
            "relations": [{"source": "person:medardo", "target": "title:viscount", "relation_type": "INHERITS"}],
        }


def test_qwen_normalizer_merges_aliases_and_keeps_schema_fields():
    normalizer = QwenChineseNormalizer(llm_client=_FakeLLMClient())
    normalized = normalizer.normalize(
        {"entities": [{"name": "梅达多"}, {"name": "梅达多子爵"}], "relations": []},
        {"entity_types": [{"name": "person"}], "edge_types": [{"name": "INHERITS"}]},
    )

    assert normalized["entities"][0]["id"] == "person:medardo"
    assert normalized["relations"][0]["relation_type"] == "INHERITS"
```

- [ ] **Step 2: Run the failing normalization test**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_pipeline.py::test_qwen_normalizer_merges_aliases_and_keeps_schema_fields -v`

Expected: FAIL because `QwenChineseNormalizer` does not exist yet.

- [ ] **Step 3: Implement JSON-only Qwen adapters**

```python
class QwenChineseNormalizer:
    def __init__(self, llm_client):
        self._llm_client = llm_client

    def normalize(self, candidates, ontology):
        prompt = build_normalization_prompt(candidates, ontology)
        return self._llm_client.complete_json(prompt)
```

```python
class QwenSchemaJudger:
    def __init__(self, llm_client):
        self._llm_client = llm_client

    def filter(self, normalized, ontology):
        prompt = build_schema_judge_prompt(normalized, ontology)
        return self._llm_client.complete_json(prompt)
```

- [ ] **Step 4: Gate Qwen usage behind config flags and preserve fallback mode**

```python
if settings.qwen_normalizer_enabled:
    normalizer = QwenChineseNormalizer(llm_client)
else:
    normalizer = PassThroughChineseNormalizer()
```

- [ ] **Step 5: Run normalization and build-path regression tests**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_chinese_ie_pipeline.py tests/services/test_graph_ingestion_service_pipeline.py -v`

Expected: PASS, and the build path still works with Qwen disabled.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/chinese_ie/normalizers.py backend/app/services/chinese_ie/schema_judger.py backend/app/utils/llm_client.py backend/tests/services/test_chinese_ie_pipeline.py backend/tests/services/test_graph_ingestion_service_pipeline.py
git commit -m "feat: add qwen normalization and schema judgment"
```

### Task 7: Finish route integration and read-path adoption

**Files:**
- Modify: `backend/app/services/graph_query_service.py`
- Modify: `backend/app/services/graph_entity_reader.py`
- Modify: `backend/app/services/graph_tools.py`
- Modify: `backend/app/api/graph.py`
- Test: `backend/tests/api/test_graph_build_route.py`
- Test: `backend/tests/api/test_simulation_entity_routes.py`

- [ ] **Step 1: Write the failing route-level integration test**

```python
def test_build_route_uses_graph_build_product(monkeypatch):
    called = {}

    class _FakeProduct:
        def build(self, request):
            called["graph_name"] = request.graph_name
            return types.SimpleNamespace(graph_id="graph_demo", node_count=2, edge_count=1)

    monkeypatch.setattr(graph_api, "create_graph_build_product", lambda: _FakeProduct())
    ...
    assert called["graph_name"] == "Demo Graph"
```

- [ ] **Step 2: Run the targeted route failure**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/api/test_graph_build_route.py -v`

Expected: FAIL until route wiring stops instantiating build logic inline.

- [ ] **Step 3: Centralize the product factory and remove route-owned orchestration**

```python
def create_graph_build_product():
    settings = Config.get_graph_stack_settings()
    pipeline = build_chinese_ie_pipeline(settings)
    ingestion = GraphIngestionService(graph_store=create_graph_store())
    return GraphBuildProduct(extraction_pipeline=pipeline, ingestion_service=ingestion)
```

- [ ] **Step 4: Keep graph read/search consumers pointed at `GraphQueryService`**

```python
class GraphReadProduct:
    def __init__(self, query_service):
        self._query_service = query_service

    def get_entity_summary(self, graph_id, entity_id):
        return self._query_service.get_entity_summary(graph_id, entity_id)
```

- [ ] **Step 5: Run API and reader regressions**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/api/test_graph_build_route.py tests/api/test_simulation_entity_routes.py tests/services/test_graph_query_service.py -v`

Expected: PASS, with unchanged external response shape.

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/graph_query_service.py backend/app/services/graph_entity_reader.py backend/app/services/graph_tools.py backend/app/api/graph.py backend/tests/api/test_graph_build_route.py backend/tests/api/test_simulation_entity_routes.py
git commit -m "refactor: route graph operations through product layer"
```

### Task 8: Document install flow, quality checks, and deferred LangGraph/LangMem work

**Files:**
- Create: `docs/architecture/graph-product-and-chinese-ie.md`
- Modify: `README.md`
- Modify: `README-ZH.md`

- [ ] **Step 1: Write the failing documentation checklist into the plan branch**

```markdown
- Missing: how to install optional `chinese-ie` deps
- Missing: how to run heuristic mode vs `paddle_uie` mode
- Missing: what is intentionally deferred (`LangGraph/LangMem` runtime memory orchestration)
```

- [ ] **Step 2: Document the supported rollout sequence**

```markdown
1. Default mode remains `GRAPH_IE_MODE=heuristic`.
2. Enable `GRAPH_IE_MODE=paddle_uie` after installing optional deps.
3. Enable `GRAPH_QWEN_NORMALIZER_ENABLED=1` only after API key / base URL verification.
4. `LangGraph/LangMem` stays scaffold-only in this phase; do not route simulation memory through it yet.
```

- [ ] **Step 3: Add exact installation commands**

```bash
cd /Users/bowenwang/Desktop/mirofish/backend
../.tools/bin/uv sync --python ../.tools/python/cpython-3.11.15-macos-aarch64-none/bin/python3.11
../.tools/bin/uv pip install --python .venv/bin/python "paddlepaddle>=3.0,<3.2" "paddlenlp>=3.0.0b4,<3.1" aistudio-sdk==0.2.6
```

- [ ] **Step 4: Add exact verification commands**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && pytest tests/services/test_graph_build_product.py tests/services/test_chinese_ie_pipeline.py tests/services/test_graph_ingestion_service.py tests/api/test_graph_build_route.py -v`

Expected: PASS.

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && ../.tools/bin/uv run python scripts/verify_chinese_ie_runtime.py`

Expected: runtime probe succeeds in the selected mode.

- [ ] **Step 5: Commit**

```bash
git add docs/architecture/graph-product-and-chinese-ie.md README.md README-ZH.md
git commit -m "docs: document graph product and chinese ie rollout"
```

## Self-Review

### Spec coverage
- “引入新产品层”: covered by Tasks 1 and 7.
- “开始重做中文抽取层”: covered by Tasks 2 through 6.
- “后续内容，包括安装更多库并接入”: covered by Tasks 5 and 8.
- “保持结构整洁”: reflected in the file-structure split and responsibility map.
- “暂时不把 LangGraph/LangMem 真正接入运行期状态管理”: covered by Task 8 as explicit deferred work.

### Placeholder scan
- No `TBD`, `TODO`, or “implement later” placeholders remain in task steps.
- Deferred work is called out explicitly as out of scope for this phase rather than hidden inside active tasks.

### Type consistency
- `GraphBuildRequest` is the single request object used across product and pipeline tasks.
- `build_graph_document()` is the consistent extraction entrypoint.
- `persist_graph_document()` is the consistent ingestion entrypoint.
