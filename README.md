# MiroFish Local

MiroFish Local is a local-first fork of MiroFish focused on running the graph memory, Chinese information extraction, and simulation orchestration stack without Zep Cloud as the main runtime dependency.

This repository keeps the MiroFish multi-agent simulation workflow, but replaces the graph/memory path with a local open-source stack and adds extraction quality work for long Chinese documents, literary texts, and simulation inputs.

## Why This Local Version Exists

The original MiroFish flow depended on online graph memory services. That is convenient for demos, but it is limiting when you need:

- Local control of extracted entities, relations, evidence, and graph memory.
- Reproducible graph build tests against real documents.
- Better Chinese extraction for people, places, titles, events, roles, artifacts, time expressions, and concepts.
- Explicit runtime ownership enhancement, and the customization ability.
- A development path that can run without treating Zep Cloud as the central contract.

## What Is Customized

- **Local graph stack:** Neo4j + Qdrant backed graph store with a local ingestion/query layer.
- **Zep removal:** active backend graph build/read/search/simulation memory paths no longer depend on `zep-cloud` or `ZEP_*`.
- **Chinese IE pipeline:** profile-aware extractor with core/supporting/semantic entity layers, relation cleanup, alias resolution, and dynamic relation schema planning.
- **LLM enhancement:** optional Qwen-compatible OpenAI API calls for ontology generation, document-level normalization, structured candidate extraction, schema judging, and relation enhancement.
- **LangGraph simulation orchestration:** simulation runner supports LangGraph as the main orchestration engine with legacy fallback.
- **Graphiti sidecar path:** Graphiti is treated as a sidecar/runtime backend rather than a same-env native dependency.
- **Graph enrichment:** graph build adds deterministic connectivity for isolated nodes and produces node summaries that update as graph relationships and simulation memory change.
- **Real-case quality checks:** scripts and tests cover Calvino literary input, real project graph smoke, Graphiti runtime contracts, and local graph output quality.

## Requirements

| Tool | Version | Purpose |
| --- | --- | --- |
| Node.js | 18+ | Frontend and root npm scripts |
| Python | 3.11 recommended | Backend runtime |
| uv | Latest | Python dependency manager |
| Docker | Recent | Neo4j + Qdrant local graph stack |
| LLM API | OpenAI-compatible | Qwen or another model for ontology and extraction enhancement |

The default examples use Alibaba Qwen via DashScope's OpenAI-compatible endpoint, but any compatible chat completion API can be used.

## Quick Start

1. Install dependencies:

```bash
npm run setup:all
```

2. Create environment file:

```bash
cp .env.example .env
```

3. Edit `.env` and set at least:

```env
LLM_API_KEY=your_api_key
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL_NAME=qwen-plus

GRAPH_LLM_API_KEY=your_api_key
GRAPH_LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
GRAPH_LLM_MODEL_NAME=qwen3.5-plus
```

4. Start local graph stack:

```bash
bash scripts/graph-stack-up.sh
```

5. Start MiroFish:

```bash
npm run dev
```

Or use the local dev host script, which also checks the graph stack:

```bash
bash scripts/dev-host.sh
```

Service URLs:

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:5001`
- Neo4j HTTP: `http://localhost:17474`
- Qdrant: `http://localhost:6333`

## Graph Stack Commands

```bash
bash scripts/graph-stack-up.sh
bash scripts/graph-stack-status.sh
bash scripts/graph-stack-logs.sh neo4j
bash scripts/graph-stack-logs.sh qdrant
bash scripts/graph-stack-down.sh
```

## Useful Runtime Switches

```env
GRAPH_STACK_ENABLED=1
GRAPH_STORE_BACKEND=neo4j_qdrant
GRAPH_RUNTIME_BACKEND=graph_store
GRAPH_SIMULATION_ENGINE=langgraph

GRAPH_IE_MODE=paddle_uie
GRAPH_UIE_MODEL=uie-nano

GRAPH_QWEN_NORMALIZER_ENABLED=1
GRAPH_QWEN_SCHEMA_JUDGE_ENABLED=1
GRAPH_QWEN_RELATION_ENHANCEMENT_ENABLED=1
GRAPH_QWEN_STRUCTURED_EXTRACTION_ENABLED=1

GRAPH_RUNTIME_BACKEND=graphiti_sidecar
GRAPHITI_SIDECAR_URL=http://127.0.0.1:8008
```

Use `GRAPH_SIMULATION_ENGINE=legacy` only as an emergency simulation fallback.

## Local UIE Model

The default local information extraction mode is:

```env
GRAPH_IE_MODE=paddle_uie
GRAPH_UIE_MODEL=uie-nano
```

`uie-nano` is a small PaddleNLP UIE model. It is fast and practical for local smoke tests, profile wiring, and low-cost development, but it is not the strongest option for high-quality entity/relation extraction on complex Chinese long documents.

You can replace it with another PaddleNLP Taskflow-compatible UIE model by changing `GRAPH_UIE_MODEL`, or point to a custom fine-tuned model directory with `GRAPH_UIE_TASK_PATH`. Larger or domain-adapted models usually improve person/place/event span quality and relation candidate coverage, at the cost of higher memory and slower extraction.

## Test And Quality Checks

Backend target checks:

```bash
cd backend
../.tools/bin/uv run python -m pytest \
  tests/services/test_graph_enrichment_service.py \
  tests/services/test_graph_store_types.py \
  tests/services/test_graph_ingestion_service.py \
  tests/services/test_local_graph_memory_updater.py \
  tests/services/test_local_graph_service.py \
  tests/services/test_chinese_ie_runtime.py \
  tests/services/test_graph_builder_service.py \
  tests/api/test_graph_build_route.py -q
```

Frontend build:

```bash
cd frontend
npm run build
```

Real-case graph checks:

```bash
cd backend
../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
../.tools/bin/uv run python scripts/run_real_case_output_report.py
../.tools/bin/uv run python scripts/run_calvino_graph_eval.py
```

Graphiti sidecar smoke:

```bash
cd backend
GRAPH_RUNTIME_BACKEND=graphiti_sidecar ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
```

## Current Limits

- `uie-nano` is the default local UIE model for portability. For better extraction quality, switch to a stronger PaddleNLP UIE model or a fine-tuned local task path.
- Local graph enrichment removes isolated nodes with transparent low-confidence edges; it does not create a fully connected graph.

## License And Upstream

This is a local-focused derivative of MiroFish. It keeps the original AGPL-3.0 license and credits the MiroFish/OASIS ecosystem for the base multi-agent simulation workflow.
