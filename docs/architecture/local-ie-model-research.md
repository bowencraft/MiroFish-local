# Local IE Model Research

## Goal

`uie-nano` is fast but weak on noisy literary PDF text. The next model-level task is to test stronger local information extraction models against the cleaned Calvino input and one non-literary fixture.

## Candidate Models

### PaddleNLP UIE Series

These are the lowest-friction options because the current runtime already uses `paddlenlp.Taskflow("information_extraction")`.

Recommended trial order:

1. `uie-base`
   - Stronger default Chinese UIE model.
   - Official architecture: 12 layers, 768 hidden size, 12 heads.
   - Best first upgrade target for local CPU/MPS-style development machines.

2. `uie-medium`
   - Middle ground between `uie-base` and small models.
   - Official architecture: 6 layers, 768 hidden size, 12 heads.
   - Useful if `uie-base` is too slow but `uie-nano` is too noisy.

3. `uie-m-base`
   - Multilingual model, useful for Chinese-English mixed texts.
   - Official architecture: 12 layers, 768 hidden size, 12 heads.
   - Worth testing on literary reports with translated names or bilingual references.

4. `uie-m-large`
   - Stronger multilingual model.
   - Official architecture: 24 layers, 1024 hidden size, 16 heads.
   - Higher expected quality, but likely too heavy for default local use.

The official PaddleNLP Taskflow docs list these models and show that `uie-nano` is the smallest Chinese model in this family. The same docs report vertical benchmark results where `uie-base` and `uie-m-large` generally outperform `uie-nano`, especially on healthcare and internet domains.

### PaddleNLP PP-UIE Series

PP-UIE is the stronger generative-style IE line. It supports entity extraction and relation extraction through schema prompts.

Recommended trial order:

1. `paddlenlp/PP-UIE-0.5B`
   - Official architecture: 24 layers, 896 hidden size, 14 heads.
   - Most realistic PP-UIE candidate for a local side experiment.
   - Official average 0-shot F1 is reported around `0.621`; 1.5B/7B/14B improve quality but require more resources.

2. `paddlenlp/PP-UIE-1.5B`
   - Better official average 0-shot F1 than 0.5B.
   - Test only if 0.5B quality is not enough and hardware permits.

3. `paddlenlp/PP-UIE-7B` / `paddlenlp/PP-UIE-14B`
   - Better reported quality, but not suitable as default local runtime without GPU planning.

## Benchmark Plan

Use the same test harness for every model:

- cleaned Calvino input: `logs/2026-04-25_llm_cleaned_extracted_text.txt`
- one non-literary project fixture
- fixed ontology/profile for `fiction_literary`
- Qwen disabled for the first pass
- Qwen enabled for the second pass

Measure:

- person node count
- noisy person node count
- place node count
- relation count
- distinct relation types
- `RELATED_TO` ratio
- runtime latency
- peak memory if available

## Recommendation

Do not replace `uie-nano` blindly. Add a benchmark script first, then test:

1. `uie-base`
2. `uie-medium`
3. `uie-m-base`
4. `paddlenlp/PP-UIE-0.5B`

If `uie-base` materially improves span boundaries without unacceptable latency, make it the recommended local default and keep `uie-nano` as a low-resource fallback.

## Sources

- PaddleNLP Taskflow model selection: https://paddlenlp.readthedocs.io/en/latest/model_zoo/taskflow.html
- PaddleNLP PP-UIE documentation: https://paddlenlp.readthedocs.io/zh/latest/llm/application/information_extraction/README.html
