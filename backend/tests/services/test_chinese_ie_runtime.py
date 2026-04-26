from app.config import Config
from app.services.chinese_ie.runtime import build_candidate_extractor


def test_graph_runtime_exposes_chinese_ie_settings(monkeypatch):
    monkeypatch.setenv("GRAPH_IE_MODE", "paddle_uie")
    monkeypatch.setenv("GRAPH_IE_DEFAULT_MODE", "paddle_uie")
    monkeypatch.setenv("GRAPH_UIE_MODEL", "uie-nano")
    monkeypatch.setenv("GRAPH_UIE_WINDOW_CHARS", "600")
    monkeypatch.setenv("GRAPH_QWEN_NORMALIZER_ENABLED", "0")
    monkeypatch.setenv("GRAPH_QWEN_SCHEMA_JUDGE_ENABLED", "1")

    settings = Config.get_graph_stack_settings()

    assert settings.ie_mode == "paddle_uie"
    assert settings.ie_default_mode == "paddle_uie"
    assert settings.uie_model == "uie-nano"
    assert settings.uie_window_chars == 600
    assert settings.qwen_normalizer_enabled is False
    assert settings.qwen_schema_judge_enabled is True


def test_runtime_builds_paddle_candidate_extractor():
    extractor = build_candidate_extractor(
        ie_mode="paddle_uie",
        uie_model="uie-nano",
        uie_task_path="/tmp/mirofish-uie",
    )

    assert extractor.__class__.__name__ == "PaddleUICandidateExtractor"


def test_graph_runtime_defaults_to_local_optimized_pipeline(monkeypatch):
    monkeypatch.delenv("GRAPH_IE_MODE", raising=False)
    monkeypatch.setenv("GRAPH_IE_DEFAULT_MODE", "paddle_uie")
    settings = Config.get_graph_stack_settings()
    assert settings.ie_mode == "paddle_uie"


def test_graphiti_runtime_is_addressable_from_config(monkeypatch):
    monkeypatch.setenv("GRAPH_RUNTIME_BACKEND", "graphiti")
    settings = Config.get_graph_stack_settings()
    assert settings.graph_runtime_backend == "graphiti"


def test_graphiti_isolated_bridge_config_is_addressable(monkeypatch):
    monkeypatch.setenv("GRAPHITI_EXECUTION_MODE", "isolated")
    monkeypatch.setenv("GRAPHITI_PYTHON_BIN", "/tmp/graphiti-python")
    monkeypatch.setenv("GRAPHITI_HELPER_SCRIPT", "/tmp/graphiti-bridge.py")
    settings = Config.get_graph_stack_settings()
    assert settings.graphiti_execution_mode == "isolated"
    assert settings.graphiti_python_bin == "/tmp/graphiti-python"
    assert settings.graphiti_helper_script == "/tmp/graphiti-bridge.py"


def test_memory_scaffold_runtime_can_be_enabled_without_simulation_cutover(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_SCAFFOLD_ENABLED", "1")
    settings = Config.get_graph_stack_settings()
    assert settings.memory_scaffold_enabled is True


def test_memory_runtime_backend_is_configurable(monkeypatch):
    monkeypatch.setenv("GRAPH_MEMORY_RUNTIME_BACKEND", "langmem")
    settings = Config.get_graph_stack_settings()
    assert settings.memory_runtime_backend == "langmem"
