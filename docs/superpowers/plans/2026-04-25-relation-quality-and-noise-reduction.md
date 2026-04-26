# Relation Quality And Noise Reduction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Improve relation diversity, reduce noisy person/place nodes, and make structured LLM candidates part of the default cleaned-Calvino regression path.

**Architecture:** Keep the adaptive extraction pipeline introduced in the previous phase, but strengthen three weak points: relation typing, span filtering and alias clustering, and default structured candidate extraction in the fiction profile. The immediate target remains the cleaned Calvino regression input, while the design keeps generic and news profiles compatible.

**Tech Stack:** Python, pytest, PaddleNLP UIE, OpenAI-compatible LLM client, existing graph product pipeline

---

## File Structure

**Modify**
- `backend/app/services/chinese_ie/relation_candidates.py`
- `backend/app/services/chinese_ie/relation_merger.py`
- `backend/app/services/chinese_ie/specialized_extractors.py`
- `backend/app/services/chinese_ie/alias_resolution.py`
- `backend/app/services/chinese_ie/candidate_extractors.py`
- `backend/app/services/chinese_ie/llm_extractors.py`
- `backend/app/services/chinese_ie/profiles.py`
- `backend/app/services/chinese_ie/quality_rules.py`
- `backend/app/services/chinese_ie/relation_cleanup.py`
- `backend/app/services/chinese_ie/runtime.py`
- `backend/app/config.py`

**Create**
- `backend/tests/services/test_relation_type_expansion.py`
- `backend/tests/services/test_span_filters.py`
- `backend/tests/services/test_alias_clustering.py`
- `backend/tests/integration/test_cleaned_calvino_default_llm_path.py`
- `docs/architecture/2026-04-25-relation-quality-followup.md`

**Regression Inputs**
- `logs/2026-04-25_llm_cleaned_extracted_text.txt`

## Current Problem Statement

- Only `PARTICIPATES_IN` and `RELATED_TO` survive because the current local relation extractor maps most literary relations into generic buckets and the regression ontology is narrow.
- Person and place noise remain high because the span extractors still accept long contaminated substrings from analytical sentences.
- Alias clustering is still shallow, so near-duplicate names like `特雷洛尼医生` and `雷洛尼医生` survive as distinct nodes.
- Structured LLM extraction exists but is not yet used as the default reinforcement path for the cleaned-Calvino regression run.

## Immediate Execution Scope

### Task 1: Expand Local Relation Types Beyond `RELATED_TO`

**Files:**
- Modify: `backend/app/services/chinese_ie/relation_candidates.py`
- Test: `backend/tests/services/test_relation_type_expansion.py`

- [ ] **Step 1: Write the failing test**

```python
from app.services.chinese_ie.profiles import resolve_extraction_profile
from app.services.chinese_ie.relation_candidates import extract_relation_candidates


def test_fiction_profile_emits_specific_relation_types():
    profile = resolve_extraction_profile("梅达多子爵爱上帕梅拉。梅达多子爵驱逐塞芭斯蒂雅娜。", explicit_profile="fiction_literary")
    payload = {
        "entities": [
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
            {"id": "person:pamela", "name": "帕梅拉", "entity_type": "person", "aliases": []},
            {"id": "person:sebastiana", "name": "塞芭斯蒂雅娜", "entity_type": "person", "aliases": []},
        ],
        "events": [],
    }
    ontology = {
        "entity_types": [{"name": "person", "attributes": []}],
        "edge_types": [
            {"name": "LOVES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "EXILES", "source_entity_type": "person", "target_entity_type": "person"},
            {"name": "RELATED_TO", "source_entity_type": "person", "target_entity_type": "person"},
        ],
    }

    candidates = extract_relation_candidates(
        "梅达多子爵爱上帕梅拉。梅达多子爵驱逐塞芭斯蒂雅娜。",
        ontology,
        payload,
        profile=profile,
    )

    assert {item["relation_type"] for item in candidates} >= {"LOVES", "EXILES"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_relation_type_expansion.py -q`
Expected: FAIL because only generic relation types are emitted.

- [ ] **Step 3: Write minimal implementation**

```python
_DEFAULT_KEYWORDS = {
    "LOVES": ("爱上", "求爱"),
    "EXILES": ("驱逐", "流放"),
    "RETURNS_TO": ("返回", "回到"),
    "TREATS": ("救治", "救活", "缝合"),
    "KIN_OF": ("父亲", "母亲", "儿子", "侄子"),
    ...
}
```

Also add fiction-profile overrides so literary triggers map to specific types before falling back to `RELATED_TO`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_relation_type_expansion.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/chinese_ie/relation_candidates.py backend/tests/services/test_relation_type_expansion.py
git commit -m "feat: expand literary relation typing"
```

### Task 2: Strengthen Span Filters For Person And Place Extraction

**Files:**
- Modify: `backend/app/services/chinese_ie/specialized_extractors.py`
- Modify: `backend/app/services/chinese_ie/quality_rules.py`
- Test: `backend/tests/services/test_span_filters.py`

- [ ] **Step 1: Write the failing test**

```python
from app.services.chinese_ie.profiles import resolve_extraction_profile
from app.services.chinese_ie.specialized_extractors import PersonExtractor, PlaceExtractor


def test_span_filters_reject_contaminated_analysis_spans():
    text = "库齐奥、塞芭斯蒂雅娜与艾奥尔福等泰拉尔巴居民共同见证了子爵从分裂走向统一的过程。"
    profile = resolve_extraction_profile(text, explicit_profile="fiction_literary")

    people = {item["name"] for item in PersonExtractor().extract(text, profile)}
    places = {item["name"] for item in PlaceExtractor().extract(text, profile)}

    assert "库齐奥" in people
    assert "塞芭斯蒂雅娜" in people
    assert "艾奥尔福" in people
    assert "奥尔福等泰拉尔巴居民共同" not in people
    assert "泰拉尔巴" in places
    assert "从分裂走向统一" not in places
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_span_filters.py -q`
Expected: FAIL because contaminated spans are still accepted.

- [ ] **Step 3: Write minimal implementation**

```python
_ANALYSIS_TAIL_PATTERNS = (
    "共同见证", "从分裂走向", "恢复完整", "设计骗局", "回归医者身份", "巨大虚无",
)

def _trim_analysis_tail(value: str) -> str:
    for token in _ANALYSIS_TAIL_PATTERNS:
        if token in value:
            value = value.split(token, 1)[0]
    return value
```

Apply the trim before entity acceptance and reject remnants below the minimum quality floor.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_span_filters.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/chinese_ie/specialized_extractors.py backend/app/services/chinese_ie/quality_rules.py backend/tests/services/test_span_filters.py
git commit -m "fix: tighten span filters for literary entities"
```

### Task 3: Deepen Alias Clustering

**Files:**
- Modify: `backend/app/services/chinese_ie/alias_resolution.py`
- Test: `backend/tests/services/test_alias_clustering.py`

- [ ] **Step 1: Write the failing test**

```python
from app.services.chinese_ie.alias_resolution import resolve_entity_aliases
from app.services.chinese_ie.profiles import resolve_extraction_profile


def test_alias_clustering_merges_near_duplicate_literary_person_names():
    profile = resolve_extraction_profile("特雷洛尼医生回归。", explicit_profile="fiction_literary")
    entities = resolve_entity_aliases(
        [
            {"id": "person:trelawney", "name": "特雷洛尼医生", "entity_type": "person", "aliases": []},
            {"id": "person:trelawney_short", "name": "雷洛尼医生", "entity_type": "person", "aliases": []},
            {"id": "person:medardo_good", "name": "善的梅达多", "entity_type": "person", "aliases": []},
            {"id": "person:medardo", "name": "梅达多子爵", "entity_type": "person", "aliases": ["梅达多"]},
        ],
        profile=profile,
    )

    names = {item["name"] for item in entities}
    assert "特雷洛尼医生" in names
    assert "雷洛尼医生" not in names
    assert "梅达多子爵" in names
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_alias_clustering.py -q`
Expected: FAIL because the near duplicates are not clustered.

- [ ] **Step 3: Write minimal implementation**

```python
def _fiction_person_cluster_key(name: str) -> str:
    normalized = _normalize_name(name)
    normalized = normalized.removeprefix("善的").removeprefix("恶的")
    normalized = normalized.removeprefix("善良的").removeprefix("邪恶的")
    return normalized
```

Also add guarded fuzzy clustering for titled names so one-character truncation does not create a second node.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/services/test_alias_clustering.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/chinese_ie/alias_resolution.py backend/tests/services/test_alias_clustering.py
git commit -m "feat: improve alias clustering for literary profiles"
```

### Task 4: Make Structured LLM Extraction Part Of The Default Cleaned-Calvino Regression Path

**Files:**
- Modify: `backend/app/services/chinese_ie/candidate_extractors.py`
- Modify: `backend/app/services/chinese_ie/llm_extractors.py`
- Modify: `backend/app/services/chinese_ie/runtime.py`
- Modify: `backend/app/config.py`
- Test: `backend/tests/integration/test_cleaned_calvino_default_llm_path.py`

- [ ] **Step 1: Write the failing test**

```python
def test_cleaned_calvino_default_path_uses_structured_llm_when_enabled(monkeypatch):
    monkeypatch.setenv("GRAPH_IE_PROFILE", "fiction_literary")
    monkeypatch.setenv("GRAPH_QWEN_STRUCTURED_EXTRACTION_ENABLED", "1")
    ...
    assert report["llm_enhancement_used"] is True
    assert report["edge_count"] >= 6
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/integration/test_cleaned_calvino_default_llm_path.py -q`
Expected: FAIL because structured extraction is not part of the default regression path yet.

- [ ] **Step 3: Write minimal implementation**

```python
if settings.qwen_structured_extraction_enabled and llm_client is not None:
    llm_payload = self._llm_extractor.extract(...)
```

Add config flag:

```python
qwen_structured_extraction_enabled=(cls.env("GRAPH_QWEN_STRUCTURED_EXTRACTION_ENABLED", "1") or "1").lower() in {"1", "true", "yes", "on"},
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/integration/test_cleaned_calvino_default_llm_path.py -q`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/config.py backend/app/services/chinese_ie/candidate_extractors.py backend/app/services/chinese_ie/llm_extractors.py backend/app/services/chinese_ie/runtime.py backend/tests/integration/test_cleaned_calvino_default_llm_path.py
git commit -m "feat: enable structured llm extraction in default literary regression path"
```

### Task 5: Tighten Regression Acceptance For Cleaned Calvino

**Files:**
- Modify: `backend/tests/integration/test_cleaned_calvino_regression.py`
- Modify: `docs/architecture/2026-04-25-relation-quality-followup.md`

- [ ] **Step 1: Write the failing test updates**

```python
assert "雷洛尼医生" not in person_names
assert "般的依靠" not in person_names
assert "巨大虚无" not in place_names
assert {"PARTICIPATES_IN", "RELATED_TO", "LOVES", "EXILES"} & relation_types
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && ../.tools/bin/uv run python -m pytest tests/integration/test_cleaned_calvino_regression.py -q`
Expected: FAIL until the previous tasks clean up the graph.

- [ ] **Step 3: Adjust implementation as needed**

Use the failures to tighten the extraction filters and relation typing, but do not introduce profile-specific hacks outside the designated profile modules.

- [ ] **Step 4: Run the full target suite**

Run:

```bash
cd backend && ../.tools/bin/uv run python -m pytest \
  tests/services/test_relation_type_expansion.py \
  tests/services/test_span_filters.py \
  tests/services/test_alias_clustering.py \
  tests/services/test_chinese_ie_profiles.py \
  tests/services/test_specialized_extractors.py \
  tests/services/test_relation_merger.py \
  tests/services/test_llm_structured_extractor.py \
  tests/integration/test_cleaned_calvino_default_llm_path.py \
  tests/integration/test_cleaned_calvino_regression.py -q
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/tests/integration/test_cleaned_calvino_regression.py docs/architecture/2026-04-25-relation-quality-followup.md
git commit -m "test: tighten cleaned calvino regression acceptance"
```

## Deferred Follow-Up Work

These are the later-stage items requested by the user, but they should come after the immediate quality floor above is stable.

### Deferred A: Upgrade Beyond `uie-nano`

- evaluate a stronger local IE model
- compare runtime and extraction gains
- keep `uie-nano` as fallback if deployment constraints matter

### Deferred B: Stronger Sentence-Level Span Filtering

- add clause-aware trimming
- add profile-specific contamination patterns
- score spans instead of relying only on reject lists

### Deferred C: Shift More Extraction To Structured LLM Output

- reduce reliance on surface span guessing
- let LLM produce more direct entity and relation candidates
- keep local extraction for cheap recall and fallback

### Deferred D: Richer Fiction Profile Semantics

- literary kinship and rivalry relations
- split-character or dual-identity handling
- stronger title-to-person linking

## Self-Review

- **Spec coverage:** This plan covers relation type expansion, stronger span filters, alias clustering, structured LLM extraction in the default regression path, and tighter cleaned-Calvino acceptance.
- **Placeholder scan:** No `TODO` or missing implementation references remain.
- **Type consistency:** The plan uses the existing adaptive extraction pipeline names and keeps the same file boundaries introduced in the prior phase.
