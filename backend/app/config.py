"""
配置管理
统一从项目根目录的 .env 文件加载配置
"""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

# 加载项目根目录的 .env 文件
# 路径: MiroFish/.env (相对于 backend/app/config.py)
project_root_env = os.path.join(os.path.dirname(__file__), '../../.env')

if os.path.exists(project_root_env):
    load_dotenv(project_root_env, override=False)
else:
    # 如果根目录没有 .env，尝试加载环境变量（用于生产环境）
    load_dotenv(override=False)


@dataclass(frozen=True)
class GraphStackSettings:
    backend: str
    neo4j_uri: str
    neo4j_user: str
    neo4j_password: str
    neo4j_database: str
    qdrant_url: str
    qdrant_api_key: str | None
    llm_model_name: str
    llm_base_url: str
    llm_api_key: str | None
    ie_mode: str
    ie_default_mode: str
    ie_profile: str | None
    uie_model: str
    uie_task_path: str | None
    uie_window_chars: int
    qwen_normalizer_enabled: bool
    qwen_schema_judge_enabled: bool
    qwen_relation_enhancement_enabled: bool
    qwen_structured_extraction_enabled: bool
    qwen_max_doc_chars: int
    qwen_max_candidates: int
    qwen_relation_fallback_mode: str
    graph_runtime_backend: str
    simulation_engine: str
    graphiti_execution_mode: str
    graphiti_python_bin: str | None
    graphiti_helper_script: str | None
    graphiti_state_file: str | None
    graphiti_sidecar_url: str | None
    graphiti_sidecar_timeout_seconds: int
    graphiti_sidecar_healthcheck_enabled: bool
    memory_scaffold_enabled: bool
    memory_runtime_backend: str


class Config:
    """Flask配置类"""

    @staticmethod
    def env(name: str, default: str | None = None) -> str | None:
        """Read an environment variable, treating empty strings as unset."""
        value = os.environ.get(name)
        if value is None:
            return default

        normalized = value.strip()
        if normalized == "":
            return default

        return normalized
    
    # Flask配置
    SECRET_KEY = os.environ.get('SECRET_KEY', 'mirofish-secret-key')
    DEBUG = os.environ.get('FLASK_DEBUG', 'True').lower() == 'true'
    
    # JSON配置 - 禁用ASCII转义，让中文直接显示（而不是 \uXXXX 格式）
    JSON_AS_ASCII = False
    
    # LLM配置（统一使用OpenAI格式）
    LLM_API_KEY = os.environ.get('LLM_API_KEY')
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'https://api.openai.com/v1')
    LLM_MODEL_NAME = os.environ.get('LLM_MODEL_NAME', 'gpt-4o-mini')
    
    # 文件上传配置
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), '../uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'md', 'txt', 'markdown'}
    
    # 文本处理配置
    DEFAULT_CHUNK_SIZE = 500  # 默认切块大小
    DEFAULT_CHUNK_OVERLAP = 50  # 默认重叠大小

    @classmethod
    def is_graph_stack_enabled(cls) -> bool:
        enabled_flag = (cls.env('GRAPH_STACK_ENABLED', '1') or '1').lower()
        return enabled_flag in {'1', 'true', 'yes', 'on'}

    @classmethod
    def get_graph_stack_settings(cls) -> GraphStackSettings:
        return GraphStackSettings(
            backend=cls.env("GRAPH_STORE_BACKEND", "neo4j_qdrant") or "neo4j_qdrant",
            neo4j_uri=cls.env("GRAPH_NEO4J_URI", "bolt://127.0.0.1:17687")
            or "bolt://127.0.0.1:17687",
            neo4j_user=cls.env("GRAPH_NEO4J_USER", "neo4j") or "neo4j",
            neo4j_password=cls.env("GRAPH_NEO4J_PASSWORD", "neo4jneo4j") or "neo4jneo4j",
            neo4j_database=cls.env("GRAPH_NEO4J_DATABASE", "neo4j") or "neo4j",
            qdrant_url=cls.env("GRAPH_QDRANT_URL", "http://127.0.0.1:6333")
            or "http://127.0.0.1:6333",
            qdrant_api_key=cls.env("GRAPH_QDRANT_API_KEY"),
            llm_model_name=cls.env("GRAPH_LLM_MODEL_NAME", cls.LLM_MODEL_NAME)
            or cls.LLM_MODEL_NAME,
            llm_base_url=cls.env("GRAPH_LLM_BASE_URL", cls.LLM_BASE_URL)
            or cls.LLM_BASE_URL,
            llm_api_key=cls.env("GRAPH_LLM_API_KEY", cls.LLM_API_KEY),
            ie_default_mode=cls.env("GRAPH_IE_DEFAULT_MODE", "paddle_uie") or "paddle_uie",
            ie_mode=cls.env("GRAPH_IE_MODE", cls.env("GRAPH_IE_DEFAULT_MODE", "paddle_uie")) or "paddle_uie",
            ie_profile=cls.env("GRAPH_IE_PROFILE"),
            uie_model=cls.env("GRAPH_UIE_MODEL", "uie-nano") or "uie-nano",
            uie_task_path=cls.env("GRAPH_UIE_TASK_PATH"),
            uie_window_chars=int(cls.env("GRAPH_UIE_WINDOW_CHARS", "600") or "600"),
            qwen_normalizer_enabled=(cls.env("GRAPH_QWEN_NORMALIZER_ENABLED", "1") or "1").lower() in {"1", "true", "yes", "on"},
            qwen_schema_judge_enabled=(cls.env("GRAPH_QWEN_SCHEMA_JUDGE_ENABLED", "1") or "1").lower() in {"1", "true", "yes", "on"},
            qwen_relation_enhancement_enabled=(cls.env("GRAPH_QWEN_RELATION_ENHANCEMENT_ENABLED", "1") or "1").lower() in {"1", "true", "yes", "on"},
            qwen_structured_extraction_enabled=(cls.env("GRAPH_QWEN_STRUCTURED_EXTRACTION_ENABLED", "1") or "1").lower() in {"1", "true", "yes", "on"},
            qwen_max_doc_chars=int(cls.env("GRAPH_QWEN_MAX_DOC_CHARS", "12000") or "12000"),
            qwen_max_candidates=int(cls.env("GRAPH_QWEN_MAX_CANDIDATES", "120") or "120"),
            qwen_relation_fallback_mode=cls.env("GRAPH_QWEN_RELATION_FALLBACK_MODE", "local") or "local",
            graph_runtime_backend=cls.env("GRAPH_RUNTIME_BACKEND", "graph_store") or "graph_store",
            simulation_engine=cls.env("GRAPH_SIMULATION_ENGINE", "langgraph") or "langgraph",
            graphiti_execution_mode=cls.env("GRAPHITI_EXECUTION_MODE", "isolated") or "isolated",
            graphiti_python_bin=cls.env("GRAPHITI_PYTHON_BIN"),
            graphiti_helper_script=cls.env("GRAPHITI_HELPER_SCRIPT"),
            graphiti_state_file=cls.env("GRAPHITI_STATE_FILE"),
            graphiti_sidecar_url=cls.env("GRAPHITI_SIDECAR_URL"),
            graphiti_sidecar_timeout_seconds=int(cls.env("GRAPHITI_SIDECAR_TIMEOUT_SECONDS", "10") or "10"),
            graphiti_sidecar_healthcheck_enabled=(cls.env("GRAPHITI_SIDECAR_HEALTHCHECK_ENABLED", "1") or "1").lower() in {"1", "true", "yes", "on"},
            memory_scaffold_enabled=(cls.env("GRAPH_MEMORY_SCAFFOLD_ENABLED", "0") or "0").lower() in {"1", "true", "yes", "on"},
            memory_runtime_backend=cls.env("GRAPH_MEMORY_RUNTIME_BACKEND", "langgraph") or "langgraph",
        )

    @classmethod
    def resolve_graph_chunk_size(cls, configured_value: int | None = None) -> int:
        if configured_value and configured_value > 0:
            return configured_value

        if cls.is_graph_stack_enabled():
            return int(cls.env('GRAPH_BUILD_CHUNK_SIZE', '3000') or '3000')

        return cls.DEFAULT_CHUNK_SIZE

    @classmethod
    def resolve_graph_chunk_overlap(cls, configured_value: int | None = None) -> int:
        if configured_value is not None and configured_value >= 0:
            return configured_value

        if cls.is_graph_stack_enabled():
            return int(cls.env('GRAPH_BUILD_CHUNK_OVERLAP', '200') or '200')

        return cls.DEFAULT_CHUNK_OVERLAP
    
    # OASIS模拟配置
    OASIS_DEFAULT_MAX_ROUNDS = int(os.environ.get('OASIS_DEFAULT_MAX_ROUNDS', '10'))
    OASIS_SIMULATION_DATA_DIR = os.path.join(os.path.dirname(__file__), '../uploads/simulations')
    
    # OASIS平台可用动作配置
    OASIS_TWITTER_ACTIONS = [
        'CREATE_POST', 'LIKE_POST', 'REPOST', 'FOLLOW', 'DO_NOTHING', 'QUOTE_POST'
    ]
    OASIS_REDDIT_ACTIONS = [
        'LIKE_POST', 'DISLIKE_POST', 'CREATE_POST', 'CREATE_COMMENT',
        'LIKE_COMMENT', 'DISLIKE_COMMENT', 'SEARCH_POSTS', 'SEARCH_USER',
        'TREND', 'REFRESH', 'DO_NOTHING', 'FOLLOW', 'MUTE'
    ]
    
    # Report Agent配置
    REPORT_AGENT_MAX_TOOL_CALLS = int(os.environ.get('REPORT_AGENT_MAX_TOOL_CALLS', '5'))
    REPORT_AGENT_MAX_REFLECTION_ROUNDS = int(os.environ.get('REPORT_AGENT_MAX_REFLECTION_ROUNDS', '2'))
    REPORT_AGENT_TEMPERATURE = float(os.environ.get('REPORT_AGENT_TEMPERATURE', '0.5'))
    
    @classmethod
    def validate(cls):
        """验证必要配置"""
        errors = []
        if not cls.LLM_API_KEY:
            errors.append("LLM_API_KEY 未配置")
        return errors
