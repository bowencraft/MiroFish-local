# Changelog

## Unreleased

This release converts the repository into a local-first MiroFish variant.

### Added

- Local graph store layer backed by Neo4j + Qdrant abstractions.
- Graph product layer for build/read flows.
- Chinese IE runtime with profile-aware extractors, alias resolution, relation cleanup, dynamic relation schema planning, and quality reports.
- Optional Qwen/OpenAI-compatible enhancement for ontology generation, normalization, schema judging, relation enhancement, and structured candidate extraction.
- LangGraph-based simulation orchestration path with legacy fallback.
- LangGraph/LangMem-compatible simulation memory checkpoint runtime.
- Graphiti isolated/sidecar runtime adapters and smoke scripts.
- Graph enrichment stage that connects isolated nodes and generates relationship-aware node summaries.
- Real-case graph quality scripts for Calvino/literary long-text evaluation and real-project smoke checks.
- Local graph stack scripts for Neo4j + Qdrant lifecycle management.

### Changed

- Replaced active Zep graph build/read/search paths with local graph services.
- Simulation memory write-back now targets the local graph stack and memory runtime.
- Frontend process view now consumes local graph snapshot fields and displays node summaries.
- README/README-ZH now describe this repository as MiroFish Local instead of the original hosted/demo project.

### Removed

- Active `zep-cloud` dependency and `ZEP_*` runtime configuration from the local graph path.
- Transitional Zep service modules from the backend runtime.
- Original README badges, demo links, community links, project statistics, and promotional content that do not apply to this local fork.

### Notes

- The local runtime still requires an OpenAI-compatible LLM API for best ontology and extraction quality.
- Graphiti is treated as a sidecar target backend, not as a same-environment native dependency.
- Local graph enrichment removes isolated nodes; it does not create all-pairs/full-connected graphs.
