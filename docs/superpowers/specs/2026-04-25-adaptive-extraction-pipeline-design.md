# Adaptive Extraction Pipeline Design

Date: 2026-04-25
Workspace: `/Users/bowenwang/Desktop/mirofish`

## Summary

This design replaces the current patch-heavy Chinese IE path with a layered extraction pipeline that is generic by default and profile-enhanced when the text type is known. The immediate regression target is [2026-04-25_llm_cleaned_extracted_text.txt](/Users/bowenwang/Desktop/mirofish/logs/2026-04-25_llm_cleaned_extracted_text.txt), but the architecture must also support modern literature, other fiction, and non-fiction inputs without rewriting the core pipeline.

The new pipeline keeps one stable execution order:

1. `preprocess`
2. `entity extraction`
3. `relation candidate extraction`
4. `llm structured extraction`
5. `merge + alias resolution`
6. `ontology cleanup + document assembly`

Profiles only shape extraction behavior and prompts. They do not change the pipeline order.

## Goals

- Improve person, place, title, and event extraction for noisy Chinese literary analysis text.
- Add a structured LLM extraction path that outputs candidates directly instead of only rewriting text.
- Merge local and LLM candidates into a single graph-ready payload with stronger alias resolution.
- Keep the framework generic so different text domains can plug in their own extraction hints.
- Use [2026-04-25_llm_cleaned_extracted_text.txt](/Users/bowenwang/Desktop/mirofish/logs/2026-04-25_llm_cleaned_extracted_text.txt) as a fixed regression input for this phase.

## Non-Goals

- Full coreference resolution across arbitrary novels.
- Perfect literary graph quality in one iteration.
- Replacing the overall graph product API or HTTP API shape.
- Removing the existing fallback path in this phase.

## Architecture

### 1. Pipeline Core

The pipeline coordinator remains the entry point for graph construction, but candidate extraction is broken into specialized stages:

- `preprocess`
  - Normalize spacing and punctuation.
  - Remove common PDF noise that survived upstream cleaning.
  - Preserve sentence boundaries because later relation extraction depends on them.

- `entity extraction`
  - Run specialized extractors by entity layer.
  - Return candidates with source metadata so later merging can prefer stronger evidence.

- `relation candidate extraction`
  - Use profile-aware relation triggers and sentence-level pairing logic.
  - Produce typed candidates with evidence snippets.

- `llm structured extraction`
  - Request JSON with `entities`, `relation_candidates`, and `events`.
  - This is a supplement to local extraction, not a replacement.

- `merge + alias resolution`
  - Combine local and LLM candidates.
  - Canonicalize aliases and remove obvious duplicates.
  - Resolve profile-specific name variants when evidence is strong enough.

- `ontology cleanup + document assembly`
  - Keep only legal entity and relation types.
  - Preserve evidence text.
  - Assemble `GraphDocument` in the existing format.

### 2. Profile System

The runtime supports mixed-mode profile selection:

- If a profile is explicitly provided, use it.
- If no profile is provided, detect the most likely profile from the text and use that.

Profiles for the first version:

- `generic`
- `fiction_literary`
- `news_analysis`

Each profile can define:

- enabled extractors
- entity hints
- relation patterns
- llm prompt style
- alias resolution rules

Profile detection is intentionally light in this phase. It only needs to distinguish broad buckets well enough to avoid obviously wrong behavior.

## Extraction Layers

### Core Entities

Always supported by the framework:

- `Person`
- `Place`
- `Organization`
- `Title`
- `Event`

### Supporting Entities

Supported as optional extractors that can feed relation extraction or graph assembly:

- `Role`
- `Artifact`
- `Time`

### Optional Semantic Layer

Not part of the mandatory graph floor for this phase:

- `Concept`

Concept extraction is useful for analytical text but should not pollute character graphs by default.

## Extractor Design

### Specialized Extractors

The first implementation introduces dedicated extractors behind a shared interface:

- `PersonExtractor`
  - detect explicit names
  - detect transliterated names
  - detect role-bound names such as `梅达多子爵`, `特雷洛尼医生`
  - detect recurring short names and map to canonical person forms

- `PlaceExtractor`
  - detect proper place names
  - detect village, battlefield, region, estate, and castle mentions

- `TitleExtractor`
  - detect social rank, office, and noble title phrases
  - connect titles to person candidates during cleanup when evidence is explicit

- `OrganizationExtractor`
  - detect factions, sects, military groups, and named institutions

- `EventExtractor`
  - detect explicit conflict, ritual, marriage, trial, exile, and medical events
  - preserve event phrases with evidence text

- `RoleExtractor`
  - detect human roles that may or may not have stable personal names
  - roles can become aliases, supporting entities, or relation anchors depending on the profile

Supporting extractor interfaces are added for:

- `ArtifactExtractor`
- `TimeExtractor`
- `ConceptExtractor`

These are framework hooks in this phase, not the main implementation focus.

### Extractor Coordination

`candidate_extractors.py` becomes a coordinator rather than the main logic container. It will:

- resolve the active profile
- call the enabled specialized extractors
- collect entities by layer
- run local relation candidate extraction
- optionally call structured LLM extraction
- return a combined candidate payload for normalization and cleanup

## LLM Structured Candidate Extraction

The current LLM usage is too indirect because it mostly rewrites or normalizes text. The new path adds a direct structured extraction step.

Input:

- cleaned document text
- active profile
- ontology summary
- local extraction hints

Output JSON:

- `entities`
- `events`
- `relation_candidates`

Rules:

- evidence must be short and document-grounded
- relation types should prefer explicit semantics over `RELATED_TO`
- aliases should be returned when the model is uncertain about canonical names

Failure handling:

- timeout or parse failure must degrade cleanly to local-only extraction
- no build request should fail just because LLM structured extraction failed

## Relation Extraction

The current relation extractor is too narrow because it relies on a tiny keyword map and full-document before/after scans. The new design makes relation extraction sentence-aware and profile-aware.

### Local Relation Candidate Extraction

For the first phase:

- split into sentences
- detect relation triggers per sentence
- pair nearby entities inside the same sentence
- allow profile-specific templates

For `fiction_literary`, the initial relation set should cover at least:

- kinship
  - `父亲`, `母亲`, `侄子`, `儿子`
- conflict
  - `决斗`, `对抗`, `驱逐`, `流放`
- attachment
  - `爱上`, `求爱`, `拒绝`
- movement
  - `前往`, `返回`, `参加`
- governance
  - `统治`, `继承`
- repair or rescue
  - `救活`, `缝合`

### Relation Merger

`relation_merger.py` should:

- merge local and LLM relation candidates
- deduplicate semantically identical edges
- prefer candidates with shorter grounded evidence
- keep stronger typed relations over `RELATED_TO`
- preserve low-confidence generic relations only when nothing stronger survives

## Alias Resolution

Alias resolution needs to move beyond simple suffix stripping.

The first version should support:

- titled and untitled person names
  - `梅达多`
  - `梅达多子爵`
- translated and transliterated variants
- role-bound references when they clearly identify a person
  - `特雷洛尼医生`
- profile-aware variants for divided-character narratives
  - `善的梅达多`
  - `恶的梅达多`

Constraints:

- avoid over-merging unrelated short names
- keep alias evidence where possible
- allow profile-specific alias rules rather than making literary assumptions global

## File-Level Changes

Primary additions or refactors are expected in:

- `backend/app/services/chinese_ie/profiles.py`
- `backend/app/services/chinese_ie/entity_extractors.py`
- `backend/app/services/chinese_ie/specialized_extractors.py`
- `backend/app/services/chinese_ie/llm_extractors.py`
- `backend/app/services/chinese_ie/relation_merger.py`
- `backend/app/services/chinese_ie/alias_resolution.py`
- `backend/app/services/chinese_ie/candidate_extractors.py`
- `backend/app/services/chinese_ie/relation_candidates.py`
- `backend/app/services/chinese_ie/canonicalization.py`

Existing product and API entry points remain stable.

## Testing Strategy

### Regression Input

Primary fixed input for this phase:

- [2026-04-25_llm_cleaned_extracted_text.txt](/Users/bowenwang/Desktop/mirofish/logs/2026-04-25_llm_cleaned_extracted_text.txt)

This file becomes the target for new extraction-focused tests.

### Test Levels

- unit tests
  - specialized extractors
  - profile detection
  - relation merger
  - alias resolution

- integration tests
  - full pipeline on the cleaned Calvino input
  - compare output floor against the current degraded baseline

### Phase-1 Acceptance Floor

Using the cleaned Calvino input, the pipeline should reliably produce:

- core people including:
  - `梅达多子爵`
  - `帕梅拉`
  - `库齐奥`
  - `特雷洛尼医生`
  - `皮埃特罗乔多`
  - `塞芭斯蒂雅娜`
  - `艾奥尔福`
- core places including:
  - `泰拉尔巴`
  - `波希米亚`
- at least one `title`
- clearly more than the current `1` edge floor
- fewer spurious long-string person nodes
- relation types with at least some explicit semantics beyond `RELATED_TO`

## Risks

- LLM extraction remains slower and less stable than local extraction.
- Aggressive alias merging can collapse distinct characters incorrectly.
- Literary profile improvements can accidentally leak assumptions into the generic profile if boundaries are not enforced.
- Supporting entities such as `Role` can overwhelm the graph if they are always promoted to first-class nodes.

## Recommendation

Implement in three steps:

1. specialized extractors for `Person / Place / Title / Event / Role`
2. structured LLM candidate extraction
3. relation merger and stronger alias resolution

Each step must land with failing tests first and must improve the cleaned Calvino regression input without breaking the existing smoke path.
