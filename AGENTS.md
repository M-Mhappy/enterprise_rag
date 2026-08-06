# AGENTS.md

本文档是给后续 AI 智能体和开发者使用的项目导航。它只保留必要核心信息，接口细节统一维护在 `docs/api.md`。

本地启动、运行和排障命令请阅读 `docs/usage.md`。

## 环境注意事项

- 当前项目运行在 Windows 工作区。
- 本地命令使用 PowerShell 7：`C:\Program Files\PowerShell\7\pwsh.exe`。
- Windows 路径优先使用 `-LiteralPath`。
- 不要打印真实 API Key。真实密钥只应放在已忽略的 `backend/.env`。
- 在 Codex 沙箱环境中，如果要真实调用 SiliconFlow / DeepSeek，后端进程需要网络权限。

## 技术栈

后端：

- Python 3.12
- FastAPI `0.115.6`
- SQLAlchemy async `2.0.36`
- PostgreSQL `16.4`
- Redis `7.4`
- Milvus Lite `3.1.1`
- pymilvus `3.0.1`
- LangGraph `0.2.60`
- DeepSeek 聊天生成
- SiliconFlow embedding，默认模型 `BAAI/bge-m3`

前端：

- Node.js 20+
- Vite
- React
- lucide-react

## 项目结构

```text
.
├── backend/                  # FastAPI 后端
│   ├── app/
│   │   ├── api/              # 路由处理和依赖注入
│   │   ├── core/             # 配置、数据库、Redis、Milvus、安全
│   │   ├── models/           # SQLAlchemy ORM 模型
│   │   ├── repositories/     # 数据库访问函数
│   │   ├── schemas/          # Pydantic 请求/响应模型
│   │   └── services/         # 业务逻辑和 RAG 流程
│   ├── milvus_data/          # 已忽略的 Milvus Lite 本地数据文件
│   ├── uploads/              # 已忽略的上传文件目录
│   └── requirements.txt
├── frontend/                 # Vite React 前端
│   └── src/
│       ├── components/       # 可复用 UI 组件
│       ├── hooks/            # 认证 hook
│       ├── lib/              # API 客户端
│       └── pages/            # Login、EmployeeChat、AdminDashboard
├── data/                     # 示例知识文档
├── docs/                     # 使用文档、阶段文档、API 文档
├── docker-compose.yml        # PostgreSQL + Redis
├── init.sql                  # 数据库表结构
└── seed.sql                  # 默认用户和默认 Prompt
```

## 后端定位

- `app/api/v1/*`：接口路由层。接口新增、字段变更、权限变更后必须同步 `docs/api.md`。
- `app/services/*`：业务编排层。文档入库、embedding、RAG、LLM、Prompt 缓存都在这里。
- `app/repositories/*`：数据库访问层。复杂 SQL 不要直接写在路由里。
- `app/models/*`：数据库 ORM 模型。
- `app/schemas/*`：Pydantic 请求/响应模型。
- `app/core/*`：配置、数据库连接、Redis、Milvus、JWT 等基础设施。

## 前端定位

- `src/lib/api.js`：前端 API 基础封装。后端接口路径或错误格式变化时，优先检查这里。
- `src/hooks/useAuth.js`：JWT 保存、登录态校验。
- `src/pages/EmployeeChat.jsx`：员工问答和历史；员工端不展示召回指标或文档来源。
- `src/pages/AdminDashboard.jsx`：管理员看板，包括文档、召回、Token、对话、Prompt。
- `src/components/*`：聊天输入、文档上传、召回日志表格等可复用组件。

## 接口维护约定

- 查询或更改任意接口前，先阅读 `docs/api.md`。
- 新增、删除或修改接口时，必须同步更新 `docs/api.md`。
- 修改接口字段时，同时检查：
  - 后端路由：`backend/app/api/v1/*`
  - 后端 schema：`backend/app/schemas/*`
  - 前端调用：`frontend/src/lib/api.js`、`frontend/src/pages/*`、`frontend/src/components/*`
- 接口关系、请求字段、响应字段、前后端调用链不要写进本文件，统一放在 `docs/api.md`。

## 关键实现约束

- `TOP_K=3`、`DENSE_TOP_K=5`、`STRUCTURE_TOP_K=5`。
- `FINAL_SCORE_THRESHOLD=0.5`，融合排序 Top3 中 `final_score > 0.5` 的 chunk 才注入 LLM。
- 文档切分固定按 Markdown `##` 章节优先；`###` 默认作为正文保留，仅当章节正文超过 `CHUNK_SIZE` 时作为二级切分线索；`###` 不进入 `section_path`。
- 查询先由 DeepSeek 基于 `文档名 + 一级章节目录` 判断是否需要知识库；不需要时直接回复。
- 同一会话窗口由 `user_id + conversation_id` 唯一识别，历史消息相互隔离。
- 查询规划会接收会话历史；需要知识库时，DeepSeek 先生成消解指代的 `standalone_question`，再生成 2 条 query variants，不再提取关键词。
- 历史上下文超过 `HISTORY_CONTEXT_LIMIT=6000` 时，压缩较早历史到 `conversations.history_summary`，最近若干轮保留原文。
- 文档上传时同时写入两个 Milvus collection：正文 chunk collection 和结构索引 collection。
- 结构索引 collection 的向量文本为 `structure_text = 文件名 + 章节标题 + chunk 内所有 ### 子标题`。
- 查询时，query variants 分别检索 structure collection Top5（分数需大于 `STRUCTURE_SCORE_THRESHOLD=0.5`）和 chunk collection Top5，同一 chunk 取最高分。
- 候选池合并结构化 Top5 和 dense Top5 后按 `structure_score * 0.4 + dense_score * 0.6` 融合排序，取 Top3。
- 文档来源、结构化排名、dense 排名、融合排名和注入状态只在管理员端可见；员工端只展示回答内容。
- MVP 阶段管理员可以查看原始对话文本，暂不做脱敏和细粒度审计角色。
- 当前版本固定使用 SiliconFlow embedding；缺少 `SILICONFLOW_API_KEY` 时上传和查询都会失败。
- 使用 `MILVUS_LITE_URI`，不要使用 `MILVUS_URI`，避免和 `pymilvus` 的远程 URI 解析冲突。
- Milvus Lite 使用进程级单例 `MilvusClient`。不要每次检索都新建 client。
- 后端运行时，不要用第二个 Python 进程检查同一个 Milvus Lite DB 文件。
- `backend/.env` 已被忽略，可能包含真实密钥。不要把密钥复制进 `.env.example` 或文档。

## 改动指南

- MVP 功能迭代时避免大范围重构。
- 必须坚持高内聚、低耦合原则，禁止为了实现目标做复杂兼容和兜底；不得不进行时先向用户确认。
- 禁止自行进行推测性扩展，任何有益扩展都必须先向用户确认再执行。
- 用户并非专家，需求或方案可能描述得不够清晰或不合理，出现这种情况时，优先与用户讨论。
- 当用户需要更新任何说明文档时，用新说明直接覆盖旧说明，不要保留已经发生更改的旧记录，确保文档只反映当前最新状态。
- 修改前端后运行 `npm run build`。
- 修改后端后在 `backend/` 下运行 `python -m compileall app`。
- 如果真实模型调用在 Codex 中报 `ConnectError`，用网络权限重启后端。
