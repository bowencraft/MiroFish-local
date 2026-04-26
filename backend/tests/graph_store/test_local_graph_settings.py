from app.config import Config


def test_graph_stack_settings_prefer_graph_prefix(monkeypatch):
    monkeypatch.setenv("GRAPH_NEO4J_URI", "bolt://127.0.0.1:17687")
    monkeypatch.setenv("GRAPH_QDRANT_URL", "http://127.0.0.1:6333")
    monkeypatch.setenv("GRAPH_LLM_MODEL_NAME", "qwen3.5-plus")

    settings = Config.get_graph_stack_settings()

    assert settings.neo4j_uri == "bolt://127.0.0.1:17687"
    assert settings.qdrant_url == "http://127.0.0.1:6333"
    assert settings.llm_model_name == "qwen3.5-plus"
    assert settings.backend == "neo4j_qdrant"


def test_graph_stack_settings_optional_keys_default_to_none(monkeypatch):
    monkeypatch.delenv("GRAPH_QDRANT_API_KEY", raising=False)
    monkeypatch.delenv("GRAPH_LLM_API_KEY", raising=False)
    monkeypatch.setattr(Config, "LLM_API_KEY", None, raising=False)

    settings = Config.get_graph_stack_settings()

    assert settings.qdrant_api_key is None
    assert settings.llm_api_key is None
