# Graph Product And Chinese IE

## Current Phase

- Public HTTP routes stay unchanged.
- `GraphBuilderService` delegates graph construction to `GraphBuildProduct`.
- `GraphBuildProduct` selects a Chinese IE pipeline through runtime settings.
- `GraphReadProduct` is the thin read facade for entity readers and report/search tools.

## Build Flow

1. Route layer accepts `/api/graph/build`.
2. `GraphBuilderService` creates a `GraphBuildRequest`.
3. `GraphBuildProduct` invokes the configured Chinese IE pipeline.
4. The pipeline returns a graph document payload.
5. `GraphIngestionService.persist_graph_document()` writes the payload into the local graph store.

## Chinese IE Modes

- `GRAPH_IE_MODE=heuristic`
  - Default mode.
  - Uses the extracted heuristic fallback copied from the prior ingestion flow.
- `GRAPH_IE_MODE=paddle_uie`
  - Requires Paddle optional dependencies.
  - Uses `PaddleUICandidateExtractor` for candidate entities.

## Qwen Hooks

- `GRAPH_QWEN_NORMALIZER_ENABLED=1`
  - Enables `QwenChineseNormalizer`.
- `GRAPH_QWEN_SCHEMA_JUDGE_ENABLED=1`
  - Enables `QwenSchemaJudger`.

Both switches are optional. If no graph LLM credentials are configured, the runtime falls back to pass-through components.

## Deferred Work

- `LangGraph/LangMem` remains deferred for simulation runtime memory orchestration.
- `Paddle UIE` currently extracts candidate entities only; relation extraction remains conservative.
- The next phase should add batch-level normalization prompts, evidence retention rules, and bad-case evaluation datasets.
