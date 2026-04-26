# Full Local Cutover Status

## Current Status

MiroFish is now runnable on the new local main path:

1. graph build runs through the current local optimized Chinese IE pipeline
2. graph read and smoke validation run through the current product-layer boundary
3. Graphiti can be exercised through the isolated runtime path
4. simulation write-back now persists graph updates and runtime checkpoints through the explicit simulation memory orchestrator
5. `GRAPH_SIMULATION_ENGINE=langgraph` now drives the monitoring/orchestration loop through a LangGraph state graph
6. Graphiti now has a formal sidecar mode in addition to the isolated compatibility bridge

This is not yet the same as "fully replaced" in the strictest `PLAN.md` sense.

## What Is Complete

1. `zep` is no longer the active runtime dependency for the main graph path.
2. `GraphBuildProduct` and `GraphReadProduct` are the stable service boundary.
3. Calvino PDF and the smoke text are now repeatable real-case regression inputs.
4. The current smoke path reports acceptance-oriented fields including invalid edge count.
5. The Graphiti isolated runtime now exposes an explicit native contract object.

## What Is Still Not Fully Replaced

1. Graphiti remains a sidecar/runtime boundary because of the `neo4j` dependency conflict; same-environment native cutover is no longer the target.
2. Simulation runtime orchestration is improved, but not every simulation control-path is yet a first-class LangGraph node set.
3. Real-case output quality is materially better, but the Calvino output is still not a polished semantic graph.

## Real-Case Commands

```bash
cd /Users/bowenwang/Desktop/mirofish/backend
../.tools/bin/uv run python scripts/run_real_case_output_report.py
../.tools/bin/uv run python scripts/run_calvino_graph_eval.py
../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
GRAPH_RUNTIME_BACKEND=graphiti GRAPHITI_EXECUTION_MODE=isolated GRAPHITI_PYTHON_BIN=.venv/bin/python GRAPHITI_HELPER_SCRIPT=/Users/bowenwang/Desktop/mirofish/backend/scripts/run_graphiti_isolated_bridge.py GRAPHITI_STATE_FILE=/tmp/mirofish-graphiti-state.json ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
GRAPH_RUNTIME_BACKEND=graphiti_sidecar ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
```

## Output Caveats

Current real-case output is good enough for regression and smoke purposes, but still has visible quality gaps:

1. Calvino now produces multiple evidence-backed edges, but some person and event names are still only partially canonicalized.
2. The smoke case now reports `invalid_edge_count=0`, but it is still a narrow acceptance fixture rather than a full product-grade scenario.

## Practical Summary

If the question is "can the repo now run on the local replacement path?", the answer is yes.

If the question is "has the repo fully reached the final ideal target from `PLAN.md`?", the answer is still no, but the remaining gap is now quality/runtime depth rather than old `zep` or same-env Graphiti compatibility.
