# Local Optimized Graph Rollout

## Staged Rollout

1. `paddle_uie` + Qwen is the default local optimized build path.
2. Bad-case regression fixtures gate quality changes.
3. `Graphiti` runtime is introduced behind the product layer through an isolated bridge adapter.
4. `LangGraph` checkpoint runtime is live behind `GraphReadProduct`, and `LangMem` is available as an optional backend when its package and provider-qualified model settings are present.

## Current Constraint

- `camel-oasis==0.2.5` pins `neo4j==5.23.0`, while `graphiti-core==0.28.2` requires `neo4j>=5.26.0`.
- The conflict is resolved by isolating Graphiti behind a bridge contract instead of embedding it in the main backend environment.

## Non-Cutover Rule

- `memory_scaffold` remains the disabled fallback; the enabled path uses the new LangGraph-backed runtime.
- Simulation runtime state remains on the current local path.
- Route contracts remain unchanged.

## Deferred Final-Mile Work

- Cut simulation memory updates over to the new checkpoint runtime
- Replace the current graph-store read adapter with a true Graphiti isolated runtime
- Expand the bad-case corpus across more domains and texts
