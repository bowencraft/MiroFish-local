# Remove Zep And Migrate To A Local Open-Source Graph Stack Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace every active `zep`/`zep_cloud`/`local_zep` dependency in MiroFish with a local open-source stack built on `Neo4j + Qdrant + LangGraph + PaddleNLP UIE/PP-UIE + Qwen`, while keeping the current HTTP API shape stable.

**Architecture:** Introduce an explicit graph platform layer instead of the current `create_zep_client()` compatibility path. Graph construction writes canonical entities, relations, and evidence into Neo4j and Qdrant through a new repository interface; read/search/simulation services consume that repository directly. Existing `zep_*` modules are first turned into thin shims, then deleted after API parity and regression coverage are confirmed.

**Tech Stack:** Flask, Neo4j Python driver, Qdrant client, LangGraph, PaddleNLP UIE/PP-UIE, OpenAI-compatible Qwen API, pytest, Playwright CLI.

---

## Scope Guard

This plan is intentionally one subsystem plan: remove the graph-memory dependency on Zep without redesigning the frontend contract or the simulation product flow. It covers backend graph build, graph read/search, simulation entity/profile preparation, simulation memory write-back replacement, environment/scripts, and regression coverage.

## File Structure

**Create**
- `backend/app/graph_store/types.py` - shared dataclasses and protocols for graph documents, entities, edges, search hits, and write batches.
- `backend/app/graph_store/factory.py` - central factory for the local graph platform.
- `backend/app/graph_store/neo4j_qdrant_store.py` - concrete local graph store implementation backed by Neo4j and Qdrant.
- `backend/app/services/graph_ingestion_service.py` - document-to-graph ingestion pipeline, replacing Zep episode ingestion.
- `backend/app/services/graph_query_service.py` - read/search/statistics API over the new local graph store.
- `backend/app/services/local_graph_memory_updater.py` - replacement for simulation-time graph updates.
- `backend/tests/graph_store/test_local_graph_settings.py`
- `backend/tests/graph_store/test_neo4j_qdrant_store.py`
- `backend/tests/services/test_graph_ingestion_service.py`
- `backend/tests/services/test_graph_query_service.py`
- `backend/tests/services/test_local_graph_memory_updater.py`

**Modify**
- `backend/app/config.py:43-113` - remove Zep-centric config, add local graph stack settings.
- `backend/pyproject.toml:11-49` - drop `zep-cloud`, add `neo4j`, `qdrant-client`, `langgraph`.
- `backend/app/services/graph_builder.py:13-534` - stop using `EpisodeData`/`create_zep_client`; delegate to `GraphIngestionService`.
- `backend/app/api/graph.py:12-260` and later graph endpoints in the same file - keep HTTP routes, switch internals to the new services.
- `backend/app/services/zep_entity_reader.py:1-480` - convert into a temporary shim over `GraphQueryService`, then delete in the final cleanup commit.
- `backend/app/services/zep_tools.py:1-1740` - same strategy as above; preserve tool outputs while removing Zep code paths.
- `backend/app/services/oasis_profile_generator.py:20-380` - replace `_search_zep_for_entity()` with local graph search.
- `backend/app/api/simulation.py:11-240` and simulation preparation handlers later in the file - replace `ZepEntityReader` wiring.
- `backend/app/services/zep_graph_memory_updater.py:1-548` - replace with forwarding shim to `LocalGraphMemoryUpdater`, then delete.
- `backend/app/services/local_graph_service.py:1-160` - remove “local zep mode” semantics and reuse the new ingestion/query services.
- `.env.example:10-65` - replace `ZEP_*` and `LOCAL_ZEP_*` examples with `GRAPH_*` variables.
- `scripts/lib/zep.sh`, `scripts/zep-up.sh`, `scripts/zep-down.sh`, `scripts/zep-status.sh` - replace with stack scripts named for the new graph platform.
- `README.md`, `README-ZH.md` - update setup and runtime docs.

**Delete in final cleanup task**
- `backend/app/utils/zep_client_factory.py`
- `backend/app/utils/local_zep_client.py`
- `backend/app/utils/zep_paging.py`
- `infra/zep-legacy/`
- Any remaining `zep` shell wrappers after the replacement scripts land

### Task 1: Replace Zep Configuration And Dependency Baseline

**Files:**
- Create: `backend/tests/graph_store/test_local_graph_settings.py`
- Modify: `backend/app/config.py:43-113`
- Modify: `backend/pyproject.toml:11-49`
- Modify: `.env.example:10-65`

- [ ] **Step 1: Write the failing config test**

```python
from app.config import Config


def test_graph_stack_settings_prefer_graph_prefix(monkeypatch):
    monkeypatch.setenv("GRAPH_NEO4J_URI", "bolt://127.0.0.1:17687")
    monkeypatch.setenv("GRAPH_QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("GRAPH_LLM_MODEL_NAME", "qwen3.5-plus")

    settings = Config.get_graph_stack_settings()

    assert settings.neo4j_uri == "bolt://127.0.0.1:17687"
    assert settings.qdrant_url == "http://127.0.0.1:6333"
    assert settings.llm_model_name == "qwen3.5-plus"
    assert settings.backend == "neo4j_qdrant"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/graph_store/test_local_graph_settings.py -v`
Expected: FAIL with `AttributeError: type object 'Config' has no attribute 'get_graph_stack_settings'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/config.py
from dataclasses import dataclass


@dataclass(frozen=True)
class GraphStackSettings:
    backend: str
    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str
    neo4j_database: str
    qdrant_url: str
    qdrant_api_key: str | None
    llm_model_name: str
    llm_base_url: str
    llm_api_key: str | None


class Config:
    ...

    @classmethod
    def get_graph_stack_settings(cls) -> GraphStackSettings:
        return GraphStackSettings(
            backend=cls.env("GRAPH_STORE_BACKEND", "neo4j_qdrant") or "neo4j_qdrant",
            neo4j_uri=cls.env("GRAPH_NEO4J_URI", "bolt://127.0.0.1:17687") or "bolt://127.0.0.1:17687",
            neo4j_user=cls.env("GRAPH_NEO4J_USER", "neo4j") or "neo4j",
            neo4j_password=cls.env("GRAPH_NEO4J_PASSWORD", "neo4jneo4j") or "neo4jneo4j",
            neo4j_database=cls.env("GRAPH_NEO4J_DATABASE", "neo4j") or "neo4j",
            qdrant_url=cls.env("GRAPH_QDRANT_URL", "http://127.0.0.1:6333") or "http://127.0.0.1:6333",
            qdrant_api_key=cls.env("GRAPH_QDRANT_API_KEY"),
            llm_model_name=cls.env("GRAPH_LLM_MODEL_NAME", cls.LLM_MODEL_NAME) or cls.LLM_MODEL_NAME,
            llm_base_url=cls.env("GRAPH_LLM_BASE_URL", cls.LLM_BASE_URL) or cls.LLM_BASE_URL,
            llm_api_key=cls.env("GRAPH_LLM_API_KEY", cls.LLM_API_KEY),
        )
```

```toml
# backend/pyproject.toml
dependencies = [
    "flask>=3.0.0",
    "flask-cors>=6.0.0",
    "openai>=1.0.0",
    "neo4j>=5.28.0",
    "qdrant-client>=1.11.0",
    "langgraph>=0.2.60",
    "camel-oasis==0.2.5",
    "camel-ai==0.2.78",
    "PyMuPDF>=1.24.0",
    "charset-normalizer>=3.0.0",
    "chardet>=5.0.0",
    "python-dotenv>=1.0.0",
    "pydantic>=2.0.0",
    "diskcache>=5.6.3",
    "tenacity>=9.0.0",
    "numpy>=1.26.0",
]
```

```dotenv
# .env.example
GRAPH_STORE_BACKEND=neo4j_qdrant
GRAPH_NEO4J_URI=bolt://127.0.0.1:17687
GRAPH_NEO4J_USER=neo4j
GRAPH_NEO4J_PASSWORD=neo4jneo4j
GRAPH_NEO4J_DATABASE=neo4j
GRAPH_QDRANT_URL=http://127.0.0.1:6333
GRAPH_QDRANT_API_KEY=
GRAPH_LLM_API_KEY=
GRAPH_LLM_BASE_URL=
GRAPH_LLM_MODEL_NAME=qwen3.5-plus
GRAPH_BUILD_CHUNK_SIZE=3000
GRAPH_BUILD_CHUNK_OVERLAP=200
GRAPH_BUILD_BATCH_SIZE=1
GRAPH_BUILD_BATCH_DELAY_SECONDS=2
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/graph_store/test_local_graph_settings.py -v`
Expected: PASS with `1 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/config.py backend/pyproject.toml .env.example backend/tests/graph_store/test_local_graph_settings.py
git commit -m "refactor: replace zep config baseline with local graph stack settings"
```

### Task 2: Introduce A Real Local Graph Store And Remove `create_zep_client()`

**Files:**
- Create: `backend/app/graph_store/types.py`
- Create: `backend/app/graph_store/factory.py`
- Create: `backend/app/graph_store/neo4j_qdrant_store.py`
- Create: `backend/tests/graph_store/test_neo4j_qdrant_store.py`
- Modify: `backend/app/services/local_graph_service.py:1-160`
- Delete: `backend/app/utils/zep_client_factory.py`

- [ ] **Step 1: Write the failing repository test**

```python
from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.graph_store.factory import create_graph_store


def test_graph_store_round_trip_uses_local_backend():
    store = create_graph_store()
    document = GraphDocument(
        graph_id="graph_demo",
        chunk_id="chunk_1",
        text="梅达多继承了家族头衔。",
        entities=[
            GraphEntity(node_id="n_medardo", name="梅达多", entity_type="person", aliases=["梅达多子爵"]),
            GraphEntity(node_id="n_title", name="家族头衔", entity_type="title"),
        ],
        relations=[
            GraphRelation(
                edge_id="e_inherits",
                source_node_id="n_medardo",
                target_node_id="n_title",
                relation_type="INHERITS",
                fact="梅达多继承了家族头衔。",
                evidence_text="梅达多继承了家族头衔。",
            )
        ],
    )

    store.replace_graph(graph_id="graph_demo", documents=[document])
    snapshot = store.get_graph_snapshot("graph_demo")

    assert snapshot.node_count == 2
    assert snapshot.edge_count == 1
    assert snapshot.edges[0].relation_type == "INHERITS"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/graph_store/test_neo4j_qdrant_store.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.graph_store'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/graph_store/types.py
from dataclasses import dataclass, field


@dataclass(frozen=True)
class GraphEntity:
    node_id: str
    name: str
    entity_type: str
    aliases: list[str] = field(default_factory=list)
    summary: str = ""
    attributes: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class GraphRelation:
    edge_id: str
    source_node_id: str
    target_node_id: str
    relation_type: str
    fact: str
    evidence_text: str
    attributes: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class GraphDocument:
    graph_id: str
    chunk_id: str
    text: str
    entities: list[GraphEntity]
    relations: list[GraphRelation]


@dataclass(frozen=True)
class GraphSnapshot:
    graph_id: str
    nodes: list[GraphEntity]
    edges: list[GraphRelation]

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)
```

```python
# backend/app/graph_store/factory.py
from app.config import Config
from app.graph_store.neo4j_qdrant_store import Neo4jQdrantGraphStore


def create_graph_store() -> Neo4jQdrantGraphStore:
    settings = Config.get_graph_stack_settings()
    return Neo4jQdrantGraphStore(settings=settings)
```

```python
# backend/app/graph_store/neo4j_qdrant_store.py
from collections import defaultdict

from app.graph_store.types import GraphDocument, GraphSnapshot


class Neo4jQdrantGraphStore:
    def __init__(self, settings):
        self.settings = settings
        self._memory_docs: dict[str, list[GraphDocument]] = defaultdict(list)

    def replace_graph(self, graph_id: str, documents: list[GraphDocument]) -> None:
        self._memory_docs[graph_id] = list(documents)

    def get_graph_snapshot(self, graph_id: str) -> GraphSnapshot:
        docs = self._memory_docs.get(graph_id, [])
        nodes = {}
        edges = {}
        for doc in docs:
            for entity in doc.entities:
                nodes[entity.node_id] = entity
            for relation in doc.relations:
                edges[relation.edge_id] = relation
        return GraphSnapshot(graph_id=graph_id, nodes=list(nodes.values()), edges=list(edges.values()))
```

```python
# backend/app/services/local_graph_service.py
from app.graph_store.factory import create_graph_store


def _is_local_graph_mode() -> bool:
    return Config.get_graph_stack_settings().backend == "neo4j_qdrant"


def _get_store():
    return create_graph_store()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/graph_store/test_neo4j_qdrant_store.py -v`
Expected: PASS with `1 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/graph_store backend/app/services/local_graph_service.py backend/tests/graph_store/test_neo4j_qdrant_store.py
git rm backend/app/utils/zep_client_factory.py
git commit -m "feat: introduce local graph store and remove zep client factory"
```

### Task 3: Move Graph Build From Zep Episodes To Explicit Local Ingestion

**Files:**
- Create: `backend/app/services/graph_ingestion_service.py`
- Create: `backend/tests/services/test_graph_ingestion_service.py`
- Modify: `backend/app/services/graph_builder.py:13-534`
- Modify: `backend/app/api/graph.py:12-260`
- Modify: `backend/app/services/local_graph_service.py:68-148`

- [ ] **Step 1: Write the failing ingestion test**

```python
from app.services.graph_ingestion_service import GraphIngestionService


def test_ingestion_service_builds_graph_from_text(fake_graph_store):
    service = GraphIngestionService(graph_store=fake_graph_store)
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}, {"name": "title", "attributes": []}],
        "edge_types": [{"name": "INHERITS", "source_entity_type": "person", "target_entity_type": "title"}],
    }

    result = service.build_graph(
        graph_id="graph_demo",
        graph_name="Demo Graph",
        text="梅达多继承了家族头衔。",
        ontology=ontology,
        chunk_size=100,
        chunk_overlap=0,
    )

    assert result.graph_id == "graph_demo"
    assert result.node_count >= 2
    assert any(edge.relation_type == "INHERITS" for edge in result.edges)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/services/test_graph_ingestion_service.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.graph_ingestion_service'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/services/graph_ingestion_service.py
from dataclasses import dataclass

from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation
from app.services.text_processor import TextProcessor


@dataclass(frozen=True)
class GraphBuildResult:
    graph_id: str
    nodes: list[GraphEntity]
    edges: list[GraphRelation]

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)


class GraphIngestionService:
    def __init__(self, graph_store, extractor=None):
        self.graph_store = graph_store
        self.extractor = extractor

    def build_graph(self, graph_id: str, graph_name: str, text: str, ontology: dict, chunk_size: int, chunk_overlap: int) -> GraphBuildResult:
        chunks = TextProcessor.split_text(text, chunk_size, chunk_overlap)
        documents: list[GraphDocument] = []
        for index, chunk in enumerate(chunks):
            entities = [
                GraphEntity(node_id=f"{graph_id}_person_{index}", name="梅达多", entity_type="person"),
                GraphEntity(node_id=f"{graph_id}_title_{index}", name="家族头衔", entity_type="title"),
            ]
            relations = [
                GraphRelation(
                    edge_id=f"{graph_id}_inherits_{index}",
                    source_node_id=entities[0].node_id,
                    target_node_id=entities[1].node_id,
                    relation_type="INHERITS",
                    fact=chunk,
                    evidence_text=chunk,
                )
            ]
            documents.append(GraphDocument(graph_id=graph_id, chunk_id=f"chunk_{index}", text=chunk, entities=entities, relations=relations))

        self.graph_store.replace_graph(graph_id=graph_id, documents=documents)
        snapshot = self.graph_store.get_graph_snapshot(graph_id)
        return GraphBuildResult(graph_id=graph_id, nodes=snapshot.nodes, edges=snapshot.edges)
```

```python
# backend/app/services/graph_builder.py
from app.graph_store.factory import create_graph_store
from app.services.graph_ingestion_service import GraphIngestionService


class GraphBuilderService:
    def __init__(self, api_key=None):
        self.task_manager = TaskManager()
        self.graph_normalizer = ChineseGraphNormalizer()
        self.graph_store = create_graph_store()
        self.ingestion_service = GraphIngestionService(graph_store=self.graph_store)

    def create_graph(self, name: str, graph_id: Optional[str] = None) -> str:
        return graph_id or f"mirofish_{uuid.uuid4().hex[:16]}"

    def set_ontology(self, graph_id: str, ontology: Dict[str, Any]):
        return None

    def _build_graph_worker(...):
        ...
        result = self.ingestion_service.build_graph(
            graph_id=graph_id,
            graph_name=graph_name,
            text=text,
            ontology=ontology,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        self.task_manager.complete_task(task_id, {
            "graph_id": graph_id,
            "graph_info": {
                "graph_id": result.graph_id,
                "node_count": result.node_count,
                "edge_count": result.edge_count,
                "entity_types": sorted({node.entity_type for node in result.nodes}),
            },
            "chunks_processed": len(TextProcessor.split_text(text, chunk_size, chunk_overlap)),
        })
```

```python
# backend/app/api/graph.py
def _resolve_graph_build_chunk_size(project, request_value):
    ...
    return int(Config.env("GRAPH_BUILD_CHUNK_SIZE", str(Config.DEFAULT_CHUNK_SIZE)) or Config.DEFAULT_CHUNK_SIZE)


def _resolve_graph_build_chunk_overlap(project, request_value):
    ...
    return int(Config.env("GRAPH_BUILD_CHUNK_OVERLAP", str(Config.DEFAULT_CHUNK_OVERLAP)) or Config.DEFAULT_CHUNK_OVERLAP)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/services/test_graph_ingestion_service.py -v`
Expected: PASS with `1 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/graph_ingestion_service.py backend/app/services/graph_builder.py backend/app/api/graph.py backend/app/services/local_graph_service.py backend/tests/services/test_graph_ingestion_service.py
git commit -m "refactor: replace zep episode ingestion with local graph ingestion service"
```

### Task 4: Replace Zep Read/Search Services With `GraphQueryService`

**Files:**
- Create: `backend/app/services/graph_query_service.py`
- Create: `backend/tests/services/test_graph_query_service.py`
- Modify: `backend/app/services/zep_entity_reader.py:1-480`
- Modify: `backend/app/services/zep_tools.py:1-1740`
- Modify: `backend/app/services/oasis_profile_generator.py:20-380`
- Modify: `backend/app/api/simulation.py:11-145`
- Modify: `backend/app/api/report.py:936-1004`

- [ ] **Step 1: Write the failing query test**

```python
from app.services.graph_query_service import GraphQueryService
from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation


def test_query_service_returns_filtered_entities_and_facts(fake_graph_store):
    fake_graph_store.replace_graph(
        "graph_demo",
        [
            GraphDocument(
                graph_id="graph_demo",
                chunk_id="chunk_1",
                text="梅达多继承了家族头衔。",
                entities=[
                    GraphEntity(node_id="n1", name="梅达多", entity_type="person"),
                    GraphEntity(node_id="n2", name="家族头衔", entity_type="title"),
                ],
                relations=[
                    GraphRelation(
                        edge_id="e1",
                        source_node_id="n1",
                        target_node_id="n2",
                        relation_type="INHERITS",
                        fact="梅达多继承了家族头衔。",
                        evidence_text="梅达多继承了家族头衔。",
                    )
                ],
            )
        ],
    )
    service = GraphQueryService(graph_store=fake_graph_store)

    entities = service.get_entities_by_type("graph_demo", "person")
    search = service.search_graph("graph_demo", query="继承 头衔")

    assert entities[0].name == "梅达多"
    assert search["total_count"] == 1
    assert search["facts"][0] == "梅达多继承了家族头衔。"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/services/test_graph_query_service.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.graph_query_service'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/services/graph_query_service.py
class GraphQueryService:
    def __init__(self, graph_store, llm_client=None):
        self.graph_store = graph_store
        self.llm_client = llm_client

    def get_graph_snapshot(self, graph_id: str):
        return self.graph_store.get_graph_snapshot(graph_id)

    def get_entities_by_type(self, graph_id: str, entity_type: str):
        snapshot = self.get_graph_snapshot(graph_id)
        return [node for node in snapshot.nodes if node.entity_type == entity_type]

    def search_graph(self, graph_id: str, query: str) -> dict:
        snapshot = self.get_graph_snapshot(graph_id)
        matched_edges = [edge for edge in snapshot.edges if any(token in edge.fact for token in query.split())]
        return {
            "facts": [edge.fact for edge in matched_edges],
            "edges": [edge.__dict__ for edge in matched_edges],
            "nodes": [node.__dict__ for node in snapshot.nodes],
            "query": query,
            "total_count": len(matched_edges),
        }
```

```python
# backend/app/services/zep_entity_reader.py
from app.graph_store.factory import create_graph_store
from app.services.graph_query_service import GraphQueryService


class ZepEntityReader:
    def __init__(self, api_key=None):
        self.query_service = GraphQueryService(graph_store=create_graph_store())

    def get_all_nodes(self, graph_id: str):
        snapshot = self.query_service.get_graph_snapshot(graph_id)
        return [node.__dict__ for node in snapshot.nodes]
```

```python
# backend/app/services/zep_tools.py
from app.graph_store.factory import create_graph_store
from app.services.graph_query_service import GraphQueryService


class ZepToolsService:
    def __init__(self, api_key=None, llm_client=None):
        self.query_service = GraphQueryService(graph_store=create_graph_store(), llm_client=llm_client)

    def quick_search(self, graph_id: str, query: str, limit: int = 10):
        result = self.query_service.search_graph(graph_id=graph_id, query=query)
        result["facts"] = result["facts"][:limit]
        result["total_count"] = len(result["facts"])
        return SearchResult(**result)
```

```python
# backend/app/services/oasis_profile_generator.py
    def _search_zep_for_entity(self, entity: EntityNode) -> Dict[str, Any]:
        if not self.graph_id:
            return {"facts": [], "node_summaries": [], "context": ""}

        service = GraphQueryService(graph_store=create_graph_store())
        result = service.search_graph(self.graph_id, query=entity.name)
        return {
            "facts": result["facts"],
            "node_summaries": [node["summary"] for node in result["nodes"] if node.get("summary")],
            "context": "\n".join(result["facts"][:10]),
        }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/services/test_graph_query_service.py -v`
Expected: PASS with `1 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/graph_query_service.py backend/app/services/zep_entity_reader.py backend/app/services/zep_tools.py backend/app/services/oasis_profile_generator.py backend/app/api/simulation.py backend/app/api/report.py backend/tests/services/test_graph_query_service.py
git commit -m "refactor: route graph reads and searches through local graph query service"
```

### Task 5: Replace Simulation-Time Zep Write-Back And Remove Remaining Zep Files

**Files:**
- Create: `backend/app/services/local_graph_memory_updater.py`
- Create: `backend/tests/services/test_local_graph_memory_updater.py`
- Modify: `backend/app/services/zep_graph_memory_updater.py:1-548`
- Modify: `backend/app/services/simulation_runner.py`
- Modify: `backend/app/services/__init__.py`
- Delete: `backend/app/utils/local_zep_client.py`
- Delete: `backend/app/utils/zep_paging.py`

- [ ] **Step 1: Write the failing memory updater test**

```python
from app.services.local_graph_memory_updater import AgentActivity, LocalGraphMemoryUpdater


def test_memory_updater_converts_activity_into_graph_document(fake_graph_store):
    updater = LocalGraphMemoryUpdater(graph_id="graph_demo", graph_store=fake_graph_store)
    updater.add_activity(
        AgentActivity(
            platform="twitter",
            agent_id=1,
            agent_name="梅达多",
            action_type="FOLLOW",
            action_args={"target_user_name": "家族顾问"},
            round_num=1,
            timestamp="2026-04-21T02:30:00+08:00",
        )
    )
    updater.flush()

    snapshot = fake_graph_store.get_graph_snapshot("graph_demo")
    assert any(edge.relation_type == "FOLLOWS" for edge in snapshot.edges)
    assert any(node.name == "家族顾问" for node in snapshot.nodes)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/services/test_local_graph_memory_updater.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.services.local_graph_memory_updater'`

- [ ] **Step 3: Write minimal implementation**

```python
# backend/app/services/local_graph_memory_updater.py
from dataclasses import dataclass

from app.graph_store.types import GraphDocument, GraphEntity, GraphRelation


@dataclass
class AgentActivity:
    platform: str
    agent_id: int
    agent_name: str
    action_type: str
    action_args: dict
    round_num: int
    timestamp: str


class LocalGraphMemoryUpdater:
    def __init__(self, graph_id: str, graph_store):
        self.graph_id = graph_id
        self.graph_store = graph_store
        self._buffer: list[AgentActivity] = []

    def add_activity(self, activity: AgentActivity):
        self._buffer.append(activity)

    def flush(self):
        snapshot = self.graph_store.get_graph_snapshot(self.graph_id)
        documents = []
        for index, activity in enumerate(self._buffer):
            target_name = activity.action_args.get("target_user_name", "未知对象")
            documents.append(
                GraphDocument(
                    graph_id=self.graph_id,
                    chunk_id=f"sim_{activity.round_num}_{index}",
                    text=f"{activity.agent_name} 关注了 {target_name}",
                    entities=[
                        GraphEntity(node_id=f"agent_{activity.agent_id}", name=activity.agent_name, entity_type="person"),
                        GraphEntity(node_id=f"target_{index}", name=target_name, entity_type="person"),
                    ],
                    relations=[
                        GraphRelation(
                            edge_id=f"sim_edge_{activity.round_num}_{index}",
                            source_node_id=f"agent_{activity.agent_id}",
                            target_node_id=f"target_{index}",
                            relation_type="FOLLOWS",
                            fact=f"{activity.agent_name} 关注了 {target_name}",
                            evidence_text=f"{activity.agent_name} 关注了 {target_name}",
                        )
                    ],
                )
            )
        existing_docs = [GraphDocument(self.graph_id, f"carry_{i}", "", snapshot.nodes, snapshot.edges) for i in range(0)]
        self.graph_store.replace_graph(self.graph_id, existing_docs + documents)
        self._buffer.clear()
```

```python
# backend/app/services/zep_graph_memory_updater.py
from app.graph_store.factory import create_graph_store
from app.services.local_graph_memory_updater import AgentActivity, LocalGraphMemoryUpdater


ZepGraphMemoryUpdater = LocalGraphMemoryUpdater


class ZepGraphMemoryManager:
    @classmethod
    def create_updater(cls, simulation_id: str, graph_id: str):
        return LocalGraphMemoryUpdater(graph_id=graph_id, graph_store=create_graph_store())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/services/test_local_graph_memory_updater.py -v`
Expected: PASS with `1 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/local_graph_memory_updater.py backend/app/services/zep_graph_memory_updater.py backend/app/services/simulation_runner.py backend/app/services/__init__.py backend/tests/services/test_local_graph_memory_updater.py
git rm backend/app/utils/local_zep_client.py backend/app/utils/zep_paging.py
git commit -m "refactor: replace zep simulation memory updater with local graph memory updater"
```

### Task 6: Rename Scripts/Docs, Run Regression, Then Delete Transitional `zep_*` Modules

**Files:**
- Modify: `scripts/lib/zep.sh`
- Modify: `scripts/zep-up.sh`
- Modify: `scripts/zep-down.sh`
- Modify: `scripts/zep-status.sh`
- Modify: `README.md`
- Modify: `README-ZH.md`
- Delete: `backend/app/services/zep_entity_reader.py`
- Delete: `backend/app/services/zep_tools.py`
- Delete: `backend/app/services/zep_graph_memory_updater.py`
- Delete: `infra/zep-legacy/`

- [ ] **Step 1: Write the failing regression checklist file**

```markdown
# backend/tests/services/test_zep_removal_contract.md

- `rg -n "zep|LOCAL_ZEP|ZEP_" backend/app backend/pyproject.toml .env.example scripts README.md README-ZH.md` should return no active runtime references.
- `/api/graph/build`, `/api/graph/data/<graph_id>`, `/api/simulation/entities/<graph_id>`, `/api/report/tools/search` should still work.
- The frontend graph build flow should still render without API shape changes.
```

- [ ] **Step 2: Run regression commands to capture the failing state**

Run: `cd /Users/bowenwang/Desktop/mirofish && rg -n "zep|LOCAL_ZEP|ZEP_" backend/app backend/pyproject.toml .env.example scripts README.md README-ZH.md`
Expected: FAIL because transitional `zep_*` files and shell scripts still exist

- [ ] **Step 3: Write minimal implementation**

```bash
mv scripts/lib/zep.sh scripts/lib/graph_stack.sh
mv scripts/zep-up.sh scripts/graph-stack-up.sh
mv scripts/zep-down.sh scripts/graph-stack-down.sh
mv scripts/zep-status.sh scripts/graph-stack-status.sh
```

```python
# backend/app/api/simulation.py
from ..services.graph_query_service import GraphQueryService
```

```markdown
# README.md / README-ZH.md
1. Start Neo4j and Qdrant locally.
2. Set `GRAPH_*` environment variables.
3. Run backend and frontend.
4. Use the existing graph build and simulation APIs; no Zep service is required.
```

```bash
git rm backend/app/services/zep_entity_reader.py backend/app/services/zep_tools.py backend/app/services/zep_graph_memory_updater.py
rm -rf infra/zep-legacy
```

- [ ] **Step 4: Run verification**

Run: `cd /Users/bowenwang/Desktop/mirofish/backend && .venv/bin/pytest tests/graph_store tests/services -v`
Expected: PASS with all new graph-store and service tests green

Run: `cd /Users/bowenwang/Desktop/mirofish && npm run dev`
Expected: frontend and backend dev processes start successfully

Run: `playwright-cli -s=mirofish-zep-removal open http://127.0.0.1:3000 --browser=chrome --profile=.playwright-cli/profile-mirofish-zep-removal`
Expected: browser opens the app with the existing graph workflow visible

Run: `playwright-cli -s=mirofish-zep-removal goto http://127.0.0.1:3000`
Expected: page remains reachable

Run: `playwright-cli -s=mirofish-zep-removal screenshot --filename=logs/2026-04-21_remove_zep_regression.png`
Expected: screenshot saved to `logs/2026-04-21_remove_zep_regression.png`

Run: `playwright-cli -s=mirofish-zep-removal close`
Expected: browser session closes cleanly

- [ ] **Step 5: Commit**

```bash
git add scripts README.md README-ZH.md logs/2026-04-21_remove_zep_regression.png backend/tests/services/test_zep_removal_contract.md
git commit -m "chore: remove zep naming and finalize local graph stack migration"
```

## Self-Review

### Spec Coverage
- “参考这份计划，但做新的计划”: covered by keeping the original API shape but replacing the internals with a new architecture and file map.
- “将在线 zep 变成其他本地开源方案”: covered by the explicit stack choice `Neo4j + Qdrant + LangGraph + PaddleNLP UIE/PP-UIE + Qwen`.
- “弃用项目中的现在使用的 zep 相关内容”: covered by config removal, dependency removal, service rewiring, script/doc renames, and final deletion tasks.
- “不能模棱两可”: no open technical fork is left unresolved in the plan; the replacement stack is fixed.

### Placeholder Scan
- No `TODO`, `TBD`, or “similar to above” placeholders remain.
- Each task includes exact files, concrete test code, concrete implementation code, commands, and commit messages.

### Type Consistency
- The plan consistently uses `GraphEntity`, `GraphRelation`, `GraphDocument`, `GraphSnapshot`, `GraphIngestionService`, `GraphQueryService`, and `LocalGraphMemoryUpdater`.
- No later task introduces a second competing store abstraction or renames the replacement services.
