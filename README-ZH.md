# MiroFish Local

MiroFish Local 是 MiroFish 的本地优先版本，重点是让图谱记忆、中文信息抽取和模拟编排在本地开源栈上运行，不再把 Zep Cloud 当作主运行时依赖。

这个仓库保留 MiroFish 的多智能体模拟工作流，但将图谱/记忆链路替换为本地图谱栈，并针对中文长文、文学文本和模拟输入做了抽取质量优化。

## 为什么需要本地版本

原始 MiroFish 的图谱记忆链路依赖在线服务。它适合演示，但在以下场景中会受限：

- 需要本地控制实体、关系、证据和图谱记忆。
- 需要对真实文档做可复现的图谱构建测试。
- 需要更强的中文人物、地点、头衔、事件、角色、物品、时间和概念抽取。
- 需要明确掌控和定制化增强链路。
- 不希望继续围绕 Zep Cloud 的 API 契约演进本地能力。

## 本地版本做了哪些定制

- **本地图谱栈**：基于 Neo4j + Qdrant 的本地图谱存储、写入和查询服务。
- **废除 Zep 主链路**：后端图谱构建、读取、搜索和模拟记忆写回不再依赖 `zep-cloud` 或 `ZEP_*`。
- **中文 IE 管线**：支持 profile 自适应，覆盖核心实体、辅助实体和语义实体层，并加入关系清洗、别名合并和动态关系 schema。
- **LLM 增强**：可接入 Qwen/OpenAI-compatible API，用于本体生成、文档级规范化、结构化候选抽取、schema 判断和关系增强。
- **LangGraph 模拟编排**：simulation runner 支持由 LangGraph 驱动主流程，并保留 legacy 回退。
- **Graphiti sidecar**：Graphiti 被收敛为 sidecar/runtime 后端，而不是同环境 native 依赖。
- **图谱 enrichment**：构图时自动消除孤立节点，并为节点生成随关系和模拟记忆更新的 summary。
- **真实案例验收**：包含 Calvino 文学文本、真实项目 smoke、Graphiti runtime 合同和本地图谱质量检查脚本。

## 环境要求

| 工具 | 版本 | 用途 |
| --- | --- | --- |
| Node.js | 18+ | 前端和根目录 npm 脚本 |
| Python | 推荐 3.11 | 后端运行时 |
| uv | 最新版 | Python 依赖管理 |
| Docker | 较新版 | Neo4j + Qdrant 本地图谱栈 |
| LLM API | OpenAI-compatible | Qwen 或其他模型，用于本体和抽取增强 |

示例配置默认使用阿里百炼 DashScope 的 OpenAI-compatible 接口，也可以替换为其他兼容模型服务。

## 快速开始

1. 安装依赖：

```bash
npm run setup:all
```

2. 创建环境变量：

```bash
cp .env.example .env
```

3. 编辑 `.env`，至少设置：

```env
LLM_API_KEY=your_api_key
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_MODEL_NAME=qwen-plus

GRAPH_LLM_API_KEY=your_api_key
GRAPH_LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
GRAPH_LLM_MODEL_NAME=qwen3.5-plus
```

4. 启动本地图谱栈：

```bash
bash scripts/graph-stack-up.sh
```

5. 启动 MiroFish：

```bash
npm run dev
```

也可以使用本地开发脚本，它会检查并启动图谱栈：

```bash
bash scripts/dev-host.sh
```

服务地址：

- 前端：`http://localhost:3000`
- 后端 API：`http://localhost:5001`
- Neo4j HTTP：`http://localhost:17474`
- Qdrant：`http://localhost:6333`

## 图谱栈命令

```bash
bash scripts/graph-stack-up.sh
bash scripts/graph-stack-status.sh
bash scripts/graph-stack-logs.sh neo4j
bash scripts/graph-stack-logs.sh qdrant
bash scripts/graph-stack-down.sh
```

## 常用运行开关

```env
GRAPH_STACK_ENABLED=1
GRAPH_STORE_BACKEND=neo4j_qdrant
GRAPH_RUNTIME_BACKEND=graph_store
GRAPH_SIMULATION_ENGINE=langgraph

GRAPH_IE_MODE=paddle_uie
GRAPH_UIE_MODEL=uie-nano

GRAPH_QWEN_NORMALIZER_ENABLED=1
GRAPH_QWEN_SCHEMA_JUDGE_ENABLED=1
GRAPH_QWEN_RELATION_ENHANCEMENT_ENABLED=1
GRAPH_QWEN_STRUCTURED_EXTRACTION_ENABLED=1

GRAPH_RUNTIME_BACKEND=graphiti_sidecar
GRAPHITI_SIDECAR_URL=http://127.0.0.1:8008
```

`GRAPH_SIMULATION_ENGINE=legacy` 只建议作为 simulation 紧急回退。

## 本地 UIE 模型

默认本地信息抽取模式是：

```env
GRAPH_IE_MODE=paddle_uie
GRAPH_UIE_MODEL=uie-nano
```

`uie-nano` 是 PaddleNLP UIE 系列中的小模型，优点是本地启动快、资源消耗低，适合 smoke test、流程联调和低成本开发验证；但它不是复杂中文长文实体/关系抽取的最强选择。

如果希望获得更好的人名、地名、事件 span 和关系候选质量，可以把 `GRAPH_UIE_MODEL` 改成其他 PaddleNLP Taskflow 兼容的 UIE 模型，或者通过 `GRAPH_UIE_TASK_PATH` 指向自己微调后的本地模型目录。更大的模型或领域微调模型通常会提升抽取质量，但会带来更高内存占用和更慢的抽取速度。

## 测试和质量检查

后端目标测试：

```bash
cd backend
../.tools/bin/uv run python -m pytest \
  tests/services/test_graph_enrichment_service.py \
  tests/services/test_graph_store_types.py \
  tests/services/test_graph_ingestion_service.py \
  tests/services/test_local_graph_memory_updater.py \
  tests/services/test_local_graph_service.py \
  tests/services/test_chinese_ie_runtime.py \
  tests/services/test_graph_builder_service.py \
  tests/api/test_graph_build_route.py -q
```

前端构建：

```bash
cd frontend
npm run build
```

真实案例图谱检查：

```bash
cd backend
../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
../.tools/bin/uv run python scripts/run_real_case_output_report.py
../.tools/bin/uv run python scripts/run_calvino_graph_eval.py
```

Graphiti sidecar smoke：

```bash
cd backend
GRAPH_RUNTIME_BACKEND=graphiti_sidecar ../.tools/bin/uv run python scripts/run_real_project_graph_smoke.py
```

## 当前限制

- `uie-nano` 是为了便携性默认启用的本地 UIE 模型。追求更高抽取质量时，建议切换到更强的 PaddleNLP UIE 模型或本地微调任务路径。
- 图谱 enrichment 会用透明的低置信边消除孤立节点，但不会生成全连接图。

## 许可证与上游

这是 MiroFish 的本地化衍生版本，保留原始 AGPL-3.0 许可证，并继续感谢 MiroFish/OASIS 生态提供的基础多智能体模拟工作流。
