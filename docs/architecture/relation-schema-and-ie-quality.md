# Relation Schema And IE Quality

## Current Direction

The graph extraction pipeline uses a controlled dynamic relation schema:

- The ontology still defines the stable graph contract.
- Extraction profiles may add bounded relation types for the current graph.
- LLM structured extraction may propose relation labels, but labels are normalized into the controlled schema before graph assembly.
- `RELATED_TO` is a last-resort relation. It is not generated from person co-occurrence alone.

For `fiction_literary`, the first profile-specific relation set includes:

- `COURTS`
- `MARRIES`
- `WITNESSES`
- `OPPOSES`
- `SPLIT_FROM`
- `REUNITES_WITH`
- `RULES_OVER`

These supplement the existing stable relations such as `LOVES`, `EXILES`, `TREATS`, `KIN_OF`, `PARTICIPATES_IN`, and `INHERITS`.

## Noise Reduction

The first stricter span filter pass targets literary-analysis artifacts that were previously misclassified as people:

- sentence tails after apposition and list structures
- role prefixes such as `骑士`
- action fragments such as `炮弹劈成善恶两半`
- rhetorical fragments such as `道德感化`
- short suffix fragments that should merge into longer aliases

This improves the cleaned Calvino regression output, but it is still a local rule layer. It should not be treated as a substitute for a stronger IE model.

## Next Research Direction

The next model-level investigation is replacing or supplementing `uie-nano` with a stronger local IE model.

Research questions:

- Which local Paddle UIE or PP-UIE model gives better Chinese literary NER boundaries without unacceptable latency?
- Does a stronger model reduce sentence-tail span pollution enough to remove some local rules?
- Can the model produce relation/event candidates with enough confidence to reduce LLM calls?
- What fallback path keeps `uie-nano` available for low-resource development machines?

The runtime default remains unchanged until that investigation has benchmark data on the cleaned Calvino input and at least one non-literary fixture.
