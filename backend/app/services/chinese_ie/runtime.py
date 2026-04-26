from __future__ import annotations

from .candidate_extractors import HeuristicChineseGraphFallback, PaddleUICandidateExtractor
from .batch_normalizers import BatchQwenChineseNormalizer
from .normalizers import PassThroughChineseNormalizer, QwenChineseNormalizer
from .pipeline import ChineseIEPipeline
from .schema_judger import PassThroughSchemaJudger, QwenSchemaJudger


def build_candidate_extractor(
    ie_mode: str,
    uie_model: str,
    uie_task_path: str | None,
    uie_window_chars: int = 600,
    *,
    llm_client=None,
    explicit_profile: str | None = None,
    structured_extraction_enabled: bool = True,
    paddle_enabled: bool = True,
):
    if ie_mode == "paddle_uie":
        try:
            return PaddleUICandidateExtractor(
                model_name=uie_model,
                task_path=uie_task_path,
                window_chars=uie_window_chars,
                llm_client=llm_client,
                explicit_profile=explicit_profile,
                structured_extraction_enabled=structured_extraction_enabled,
                paddle_enabled=paddle_enabled,
            )
        except Exception:
            return HeuristicChineseGraphFallback()
    return HeuristicChineseGraphFallback()


def build_chinese_ie_pipeline(
    settings,
    llm_client=None,
    explicit_profile: str | None = None,
    *,
    paddle_enabled: bool = True,
):
    candidate_extractor = build_candidate_extractor(
        ie_mode=settings.ie_mode,
        uie_model=settings.uie_model,
        uie_task_path=settings.uie_task_path,
        uie_window_chars=settings.uie_window_chars,
        llm_client=llm_client,
        explicit_profile=explicit_profile or getattr(settings, "ie_profile", None),
        structured_extraction_enabled=getattr(settings, "qwen_structured_extraction_enabled", True),
        paddle_enabled=paddle_enabled,
    )
    if settings.qwen_normalizer_enabled and llm_client is not None:
        normalizer = BatchQwenChineseNormalizer(
            llm_client=llm_client,
            max_doc_chars=settings.qwen_max_doc_chars,
            max_candidates=settings.qwen_max_candidates,
            relation_enhancement_enabled=settings.qwen_relation_enhancement_enabled,
            fallback_mode=settings.qwen_relation_fallback_mode,
        )
    else:
        normalizer = PassThroughChineseNormalizer()

    if settings.qwen_schema_judge_enabled and llm_client is not None:
        schema_judger = QwenSchemaJudger(llm_client=llm_client)
    else:
        schema_judger = PassThroughSchemaJudger()

    return ChineseIEPipeline(
        candidate_extractor=candidate_extractor,
        normalizer=normalizer,
        schema_judger=schema_judger,
    )
