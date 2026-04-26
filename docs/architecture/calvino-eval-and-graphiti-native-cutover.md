# Calvino Eval And Graphiti Native Cutover

## What This Stage Added

This stage makes the supplied Calvino PDF a durable high-complexity evaluation input and extends the isolated Graphiti runtime path so it can be exercised through the same build and read smoke flow as the main local graph backend.

The stage also cuts simulation write-back onto the new memory runtime by persisting a checkpoint after each graph-memory flush.

## Calvino Evaluation Commands

```bash
cd /Users/bowenwang/Desktop/mirofish/backend
../.tools/bin/uv run python scripts/build_calvino_pdf_fixture.py
../.tools/bin/uv run python scripts/run_calvino_graph_eval.py
```

The current Calvino fixture proves that the pipeline can process a long-form relationship-dense Chinese literary analysis document and preserve a stable evaluation target in regression runs.

## Graphiti Isolated Smoke

```bash
cd /Users/bowenwang/Desktop/mirofish/backend
GRAPH_RUNTIME_BACKEND=graphiti \
GRAPHITI_EXECUTION_MODE=isolated \
GRAPHITI_PYTHON_BIN=.venv/bin/python \
GRAPHITI_HELPER_SCRIPT=/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_isolated_bridge.py \
GRAPHITI_STATE_FILE=/tmp/mirofish-graphiti-state.json \
../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
```

This path currently uses an isolated execution contract because `camel-oasis==0.2.5` and `graphiti-core==0.28.2` cannot share the same `neo4j` dependency range in one backend environment.

## Simulation Memory Runtime

Simulation graph write-back now persists:

1. The updated graph snapshot through the local graph store.
2. A memory checkpoint with source metadata and send statistics through the configured memory runtime.

This is enough to prove that simulation write-back is no longer local-graph-only.

## Remaining Before Full Replacement

1. Replace the isolated helper internals with true Graphiti-native persistence and search behavior.
2. Move simulation runtime orchestration itself onto `LangGraph` / `LangMem`, rather than only checkpoint persistence.
3. Expand the high-complexity corpus beyond the Calvino report and compare extraction quality across more relationship-dense Chinese documents.
