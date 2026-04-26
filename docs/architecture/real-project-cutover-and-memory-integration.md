# Real Project Cutover And Memory Integration

## Current Readiness Bar

Real-project-ready currently means:

1. Graph build succeeds through the real product-layer flow.
2. Statistics and search read from the same built graph.
3. Memory runtime can write and read a checkpoint through the `GraphReadProduct` boundary.

## Implemented Smoke Commands

```bash
cd /Users/bowenwang/Desktop/mirofish/backend
../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
../.tools/bin/uv run python scripts/run_memory_runtime_smoke.py
```

## Memory Runtime

- `GRAPH_MEMORY_SCAFFOLD_ENABLED=1` enables the real checkpoint runtime.
- `GRAPH_MEMORY_RUNTIME_BACKEND=langgraph` is the safe default.
- `GRAPH_MEMORY_RUNTIME_BACKEND=langmem` is supported when the `langmem` package is installed.
- `langmem` manager creation remains configuration-gated until `GRAPH_LLM_MODEL_NAME` is expressed as a provider-qualified LangChain model id such as `openai:gpt-4o-mini`.

## Graphiti Constraint

- `camel-oasis==0.2.5` requires `neo4j==5.23.0`.
- `graphiti-core==0.28.2` requires `neo4j>=5.26.0`.
- Because those constraints are unsatisfiable in one environment, Graphiti is kept behind an isolated bridge contract instead of embedding it in the main backend virtualenv.
- The active isolated bridge path is configured through `GRAPHITI_EXECUTION_MODE`, `GRAPHITI_PYTHON_BIN`, `GRAPHITI_HELPER_SCRIPT`, and optional `GRAPHITI_STATE_FILE`.
