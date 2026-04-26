from __future__ import annotations

from app.services.ontology_generator import OntologyGenerator


class _TimeoutLLMClient:
    def chat_json(self, *args, **kwargs):
        raise TimeoutError("llm timeout")


def test_ontology_generator_falls_back_to_local_schema_on_llm_failure():
    generator = OntologyGenerator(llm_client=_TimeoutLLMClient())

    result = generator.generate(
        document_texts=["梅达多继承了家族头衔。阿达尔达公开反对，媒体开始报道。"],
        simulation_requirement="模拟围绕继承争议的社交媒体舆论传播",
    )

    entity_names = [item["name"] for item in result["entity_types"]]
    edge_names = [item["name"] for item in result["edge_types"]]

    assert len(result["entity_types"]) == 10
    assert "Person" in entity_names
    assert "Organization" in entity_names
    assert len(result["edge_types"]) >= 6
    assert "REPORTS_ON" in edge_names
    assert result["analysis_summary"]


def test_ontology_generator_uses_literary_fallback_schema():
    generator = OntologyGenerator(llm_client=_TimeoutLLMClient())

    result = generator.generate(
        document_texts=["梅达多子爵爱上帕梅拉，并在泰拉尔巴展开决斗。"],
        simulation_requirement="分析小说人物关系",
        content_profile="fiction_literary",
    )

    entity_names = {item["name"] for item in result["entity_types"]}
    edge_names = {item["name"] for item in result["edge_types"]}

    assert {"Person", "Place", "Title", "Event"} <= entity_names
    assert {"COURTS", "MARRIES", "OPPOSES", "PARTICIPATES_IN"} <= edge_names
