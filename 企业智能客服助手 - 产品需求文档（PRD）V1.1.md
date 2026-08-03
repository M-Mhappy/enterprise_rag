# 企业智能客服助手 - 产品需求文档（PRD）V1.1

---

## 一、项目概述

### 1.1 项目名称

**Enterprise Copilot**（企业智能客服助手）

### 1.2 一句话定位

为企业员工提供基于RAG（检索增强生成）的智能问答系统，管理员可管理知识库、监控检索质量、查看全量对话数据。

### 1.3 核心价值

- **员工侧**：通过自然语言提问，快速获取企业政策、流程、福利等信息（如“年假几天？”“怎么报销？”）
- **管理员侧**：上传/更新知识文档、调优系统提示词、监控向量检索质量、查看Token消耗

### 1.4 MVP范围（V1.1）

| 角色               | 核心功能                                                     | 优先级 |
|:---------------- |:-------------------------------------------------------- |:--- |
| **员工（Employee）** | 登录、发起问答、查看个人历史对话                                         | P0  |
| **管理员（Admin）**   | 登录、上传Word/MD文档、修改System Prompt、查看所有对话、查看检索召回日志、查看Token统计 | P0  |

**明确不做（V1范围外）**：

- ❌ 用户注册（账号由管理员预置）
- ❌ 图片/表格OCR识别（仅提取纯文本）
- ❌ 对话脱敏、细粒度审计、部门级知识权限隔离（V1管理员可查看员工对话原文，后续版本补充企业级数据治理）

---

## 二、技术栈（生产级路线）

| 层级            | 技术选型                 | 版本/备注               | 决策依据                            |
|:------------- |:-------------------- |:------------------- |:------------------------------- |
| **后端框架**      | FastAPI              | 0.115+              | 异步高性能，自动生成OpenAPI文档             |
| **Agent编排**   | LangGraph            | 0.2.0+              | 状态机可控，支持检索→生成的条件路由              |
| **LLM**       | DeepSeek V4 Flash    | `deepseek-v4-flash` | 中文能力优秀，成本低；价格以官方最新计费页为准          |
| **Embedding** | BAAI/bge-m3（硅基流动API） | 1024维               | 中文SOTA，免费额度充足                   |
| **向量数据库**     | Milvus Lite（嵌入式）     | pymilvus 2.4+       | MVP/学习阶段无需额外部署；通过客户端封装保留迁移到Milvus Standalone/Cloud的路径 |
| **关系数据库**     | PostgreSQL           | 16.4（Docker）        | 用户、对话、日志存储                      |
| **缓存**        | Redis                | 7.4（Docker）         | System Prompt缓存（TTL=60s）        |
| **对象存储**      | 本地文件系统               | `./uploads/`        | MVP阶段无需OSS/MinIO                |
| **前端框架**      | React + Vite         | 18.3+ / 5.0+        | 成熟生态，组件化开发                      |
| **UI组件库**     | Ant Design           | 5.x                 | 中文友好，后台管理组件丰富                   |
| **认证方式**      | JWT（HS256）           | PyJWT               | 无状态认证，适合前后端分离                   |
| **密码哈希**      | bcrypt               | cost=12             | 抗GPU破解                          |
| **部署方式**      | Docker Compose       | -                   | PostgreSQL + Redis容器化，后端/前端本地运行 |

---

## 三、核心数据模型（8张表）

### 3.1 表结构定义（PostgreSQL）

| 表名                     | 核心字段                                                                                                                                                        | 用途                      |
|:---------------------- |:----------------------------------------------------------------------------------------------------------------------------------------------------------- |:----------------------- |
| `users`                | id, email, password_hash, role(admin/employee), full_name, is_active                                                                                        | 用户认证与权限                 |
| `documents`            | id, filename, file_path, uploaded_by, chunk_count                                                                                                           | 上传文档元数据                 |
| `conversations`        | id, user_id, title, created_at, updated_at                                                                                                                  | 对话会话                    |
| `messages`             | id, conversation_id, role(user/assistant), content, citations(JSONB), input_tokens, output_tokens                                                           | 单条问答记录                  |
| `retrieval_logs`       | id, conversation_id, message_id, user_id, query_text, retrieved_chunks(JSONB), hit_count, top1_score, avg_score, embedding_latency_ms, retrieval_latency_ms | **RAG召回日志**（管理员看板核心）    |
| `system_prompt_config` | id, prompt_text, updated_by, updated_at                                                                                                                     | 当前生效的System Prompt（仅一行） |
| `token_usage_logs`     | id, user_id, conversation_id, message_id, provider, model_name, input_tokens, output_tokens, total_tokens, estimated_cost, created_at                       | 每次模型调用明细                |
| `token_usage_daily`    | user_id, date, total_input_tokens, total_output_tokens                                                                                                      | Token每日聚合统计             |

### 3.2 关键字段详情

**`messages.citations`（JSONB）示例**：

```json
[
  {"doc_id": 1, "doc_name": "员工手册_v2.md", "section_path": "第四章 假期管理 > 4.1 年休假", "chunk_index": 12},
  {"doc_id": 2, "doc_name": "薪酬福利制度.md", "section_path": "第四章 福利体系 > 4.3 带薪假期", "chunk_index": 8}
]
```

**`retrieval_logs.retrieved_chunks`（JSONB）示例**：

```json
[
  {
    "chunk_id": "milvus_123",
    "doc_id": 1,
    "doc_name": "员工手册_v2.md",
    "section_path": "第四章 假期管理 > 4.1 年休假",
    "chunk_index": 12,
    "chunk_text": "章节标题：第四章 假期管理\n内容：\n### 4.1 年休假\n年假标准为每年10个工作日...",
    "dense_rank": 2,
    "dense_score": 0.6725,
    "sparse_rank": 1,
    "sparse_score": 5.3821,
    "rerank_rank": 1,
    "rerank_score": 0.8341,
    "similarity_score": 0.8341,
    "rank": 1,
    "retrieval_source": "hybrid",
    "injected": true
  }
]
```

### 3.3 Milvus Collection设计

| 字段名          | 类型           | 维度    | 索引                             | 说明           |
|:------------ |:------------ |:----- |:------------------------------ |:------------ |
| `id`         | INT64        | -     | 主键                             | 自动生成         |
| `doc_id`     | INT64        | -     | 标量索引                           | 关联documents表 |
| `doc_name`   | VARCHAR      | 512   | 否                              | 文档名          |
| `section_path` | VARCHAR    | 1024  | 否                              | 章节标题路径      |
| `chunk_index` | INT64       | -     | 否                              | 全文chunk序号    |
| `chunk_text` | VARCHAR      | 65535 | 否                              | 原始文本         |
| `embedding`  | FLOAT_VECTOR | 1024  | HNSW（M=16, efConstruction=200） | BGE-M3向量     |
| `metadata`   | JSON         | -     | 否                              | 文档名/章节路径/chunk序号/小节拆分序号 |

**相似度度量**：`COSINE`（余弦相似度）

---

## 四、核心业务流程

### 4.1 文档上传流程（管理员）

```
1. 管理员登录 → 进入文档管理页
2. 上传.docx或.md文件（≤10MB）
3. 后端接收文件：
   a. 保存到 ./uploads/{year}/{month}/{uuid}.{ext}
   b. 解析文档提取纯文本（Markdown文件名等同文档标题；正文中以##表示章节标题，###表示章节内子标题）
   c. 分块处理：一个基础chunk=##章节标题+章节内容；章节正文超过CHUNK_SIZE时，优先按###子标题切分，否则按句末标点切分
   d. 对每个chunk调用BGE-M3 API生成1024维向量
   e. 批量插入Milvus（一次性提交所有chunks）
4. 记录Document元数据到PostgreSQL
5. 返回前端：上传成功 + chunk数量
6. （失败回滚）如果任何步骤失败，删除已插向量和本地文件，返回错误
```

### 4.2 问答流程（员工）

```
1. 员工登录 → 发起提问（POST /api/v1/chat）
2. 后端接收请求：
   a. 从Redis读取System Prompt（若无则从PG加载并缓存，TTL=60s）
   b. 将用户提问通过BGE-M3转为向量
   c. Milvus执行BGE-M3 dense Top4检索，本地BM25执行Top4稀疏检索，合并去重后进入候选池
   d. 检查检索结果：
      - 使用BAAI/bge-reranker-v2-m3对候选池重排序并取Top4
      - rerank Top4中分数>0.55的chunk注入Prompt
      - 若无注入chunk → 直接返回"知识库无相关内容，请咨询有关人员。"
      - 若有高置信结果 → 组装Prompt（System + 知识片段 + 最近3轮对话历史）
   e. 调用DeepSeek V4 Flash生成回答
   f. 员工端只返回回答内容，召回来源与排名仅在管理员端可见
3. 同步写入PostgreSQL（事务）：
   a. 创建/更新Conversation
   b. 插入User Message
   c. 插入Assistant Message（含citations JSONB）
   d. 插入Retrieval Log（含完整召回JSON）
   e. 插入Token Usage明细（关联到message），并更新每日聚合
4. 返回前端：{ answer, citations, conversation_id, tokens_used }
```

### 4.3 召回日志采集（关键监控点）

- **采集时机**：每次问答流程中的步骤2.c执行后，立即记录检索详情
- **采集内容**：Query文本、rerank Top4 chunks、dense/BM25原始排名、rerank分数、是否注入LLM、检索耗时、向量化耗时
- **写入方式**：同步写入PostgreSQL（确保不丢失），不影响主流程性能（使用数据库连接池）
- **零召回规则**：rerank Top4中没有分数大于0.55的chunk时视为知识不足；该阈值V1固定，不提供管理员调节入口

---

## 五、API接口契约

### 5.1 认证接口

| 方法   | 路径                   | 请求体                   | 响应                                            | 权限  |
|:---- |:-------------------- |:--------------------- |:--------------------------------------------- |:--- |
| POST | `/api/v1/auth/login` | `{ email, password }` | `{ access_token, token_type, user_id, role }` | 公开  |

### 5.2 员工接口（需JWT）

| 方法   | 路径                                       | 请求体                              | 响应                                                    | 权限            |
|:---- |:---------------------------------------- |:-------------------------------- |:----------------------------------------------------- |:------------- |
| POST | `/api/v1/chat`                           | `{ question, conversation_id? }` | `{ answer, citations, conversation_id, tokens_used }` | employee      |
| GET  | `/api/v1/chat/history`                   | Query: `?limit=20&offset=0`      | `{ conversations: [...] }`                            | employee（仅本人） |
| GET  | `/api/v1/chat/history/{conversation_id}` | -                                | `{ messages: [...] }`                                 | employee（仅本人） |

### 5.3 管理员接口（需JWT + role=admin）

| 方法     | 路径                                 | 请求体                                                                                 | 响应                                                               | 用途                |
|:------ |:---------------------------------- |:----------------------------------------------------------------------------------- |:---------------------------------------------------------------- |:----------------- |
| POST   | `/api/v1/admin/documents`          | `multipart/form-data` (file)                                                        | `{ doc_id, filename, chunk_count }`                              | 上传文档              |
| GET    | `/api/v1/admin/documents`          | -                                                                                   | `{ documents: [...] }`                                           | 查看所有文档            |
| DELETE | `/api/v1/admin/documents/{doc_id}` | -                                                                                   | `{ status: "deleted" }`                                          | 删除文档（同时删Milvus向量） |
| PUT    | `/api/v1/admin/system-prompt`      | `{ prompt_text }`                                                                   | `{ status: "updated", version }`                                 | 修改System Prompt   |
| GET    | `/api/v1/admin/system-prompt`      | -                                                                                   | `{ prompt_text, updated_at }`                                    | 查看当前Prompt        |
| GET    | `/api/v1/admin/conversations`      | Query: `?user_id=&limit=`                                                           | `{ conversations: [...] }`                                       | 查看所有员工对话          |
| GET    | `/api/v1/admin/retrieval-logs`     | Query: `?page=&page_size=&start_date=&end_date=&user_id=&min_score=&only_zero_hits` | `{ logs: [...], total }`                                         | **查看召回日志**        |
| GET    | `/api/v1/admin/retrieval-stats`    | Query: `?days=7`                                                                    | `{ total_queries, zero_hit_count, avg_top1_score, avg_latency }` | **召回统计看板**        |
| GET    | `/api/v1/admin/top-documents`      | Query: `?limit=10`                                                                  | `[ { doc_id, doc_name, hit_count } ]`                            | **文档命中排行**        |
| GET    | `/api/v1/admin/tokens`             | Query: `?start_date=&end_date=`                                                     | `{ total_tokens, per_user: [...] }`                              | Token统计           |
| GET    | `/api/v1/admin/token-usage-logs`   | Query: `?page=&page_size=&start_date=&end_date=&user_id=`                           | `{ logs: [...], total }`                                         | Token调用明细         |

---

## 六、LangGraph状态图（Agent核心）

### 6.1 节点定义

| 节点名               | 职责                   | 输入                                                 | 输出                                                     |
|:----------------- |:-------------------- |:-------------------------------------------------- |:------------------------------------------------------ |
| `retrieve`        | 向量检索                 | query_text                                         | retrieved_chunks, embedding_latency, retrieval_latency |
| `check_knowledge` | 检查检索是否为空或低置信度         | retrieved_chunks, top1_score                       | 条件路由（有/无知识）                                            |
| `generate`        | 调用DeepSeek生成回答       | query + retrieved_chunks + system_prompt + history | answer, citations, tokens_used                         |
| `log_metrics`     | 写入数据库（对话+召回日志+Token） | 所有上下文                                              | 无（副作用）                                                 |

### 6.2 边与路由逻辑

```
START → retrieve → check_knowledge
  ├─ 如果有知识（rerank Top4中存在分数 > 0.55 的chunk）→ generate → log_metrics → END
  └─ 如果无知识（无chunk超过阈值）→ 直接构造"无答案"响应 → log_metrics → END

说明：无循环，单次执行完成（有向无环图）
```

---

## 七、开发环境与启动流程

### 7.1 前置依赖（需本地安装）

| 软件             | 版本          | 用途                   |
|:-------------- |:----------- |:-------------------- |
| Python         | 3.11.x      | 后端运行环境               |
| Node.js        | 20.x LTS    | 前端构建                 |
| Docker Desktop | 最新版（WSL2后端） | PostgreSQL + Redis容器 |
| Git            | 最新版         | 版本管理（可选）             |

---

## 八、项目目录结构（Codex生成框架）

```
enterprise-copilot/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── auth.py          # 登录接口
│   │   │       ├── chat.py          # 问答接口
│   │   │       ├── admin.py         # 文档管理、Prompt、统计
│   │   │       └── dashboard.py     # 召回日志、Token统计
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic Settings配置
│   │   │   ├── database.py          # SQLAlchemy异步引擎
│   │   │   ├── milvus_client.py     # Milvus Lite初始化
│   │   │   └── security.py          # JWT + bcrypt
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── document.py
│   │   │   ├── conversation.py
│   │   │   ├── message.py
│   │   │   ├── retrieval_log.py
│   │   │   └── system_prompt.py
│   │   ├── services/
│   │   │   ├── rag_engine.py        # LangGraph状态机
│   │   │   ├── embedding.py         # BGE API调用
│   │   │   ├── llm.py               # DeepSeek API调用
│   │   │   ├── document_parser.py   # Word/MD解析+分块
│   │   │   └── storage.py           # 本地文件读写
│   │   ├── utils/
│   │   │   └── redis_client.py      # Redis连接池
│   │   └── main.py                  # FastAPI入口
│   ├── uploads/                     # 本地文件存储
│   ├── milvus_data/                 # Milvus Lite数据文件
│   ├── scripts/
│   │   └── init_milvus.py          # Milvus Lite Collection初始化脚本
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Login.jsx
│   │   │   ├── EmployeeChat.jsx
│   │   │   └── AdminDashboard.jsx   # 含文档管理/召回日志/Prompt编辑
│   │   ├── components/
│   │   │   ├── ChatBox.jsx
│   │   │   ├── DocumentUploader.jsx
│   │   │   └── RetrievalLogTable.jsx # 召回日志表格
│   │   ├── hooks/
│   │   │   └── useAuth.js           # JWT管理
│   │   └── App.jsx
│   └── package.json
├── docker-compose.yml                 # PostgreSQL + Redis本地基础设施
├── init.sql                           # 数据库初始化脚本
├── seed.sql                           # 预置账号与默认Prompt
└── README.md
```

---

## 九、核心配置参数（可调优）

| 参数                             | 值      | 说明                             |
|:------------------------------ |:------ |:------------------------------ |
| `CHUNK_SIZE`                   | 512    | 单个结构化chunk正文目标字符数；超长内容按句末标点拆分 |
| `TOP_K`                        | 4      | rerank后保留的候选数                   |
| `DENSE_TOP_K`                  | 4      | BGE-M3 dense召回数                    |
| `SPARSE_TOP_K`                 | 4      | 本地BM25召回数                         |
| `RERANK_SCORE_THRESHOLD`       | 0.55   | rerank后注入LLM的判定阈值（V1固定，不提供管理员调节） |
| `MILVUS_INDEX_TYPE`            | HNSW   | 索引类型（M=16, efConstruction=200）；若Milvus Lite环境不支持则回退FLAT |
| `MILVUS_METRIC_TYPE`           | COSINE | 相似度度量                          |
| `MAX_HISTORY_ROUNDS`           | 3      | 多轮对话保留最近N轮                     |
| `REDIS_PROMPT_TTL`             | 60     | System Prompt缓存秒数              |
| `JWT_EXPIRE_DAYS`              | 7      | Token有效期                       |
| `RATE_LIMIT_PER_MINUTE`        | 20     | 每用户每分钟请求上限                     |
| `FILE_MAX_SIZE_MB`             | 10     | 单文档上传大小限制                      |
| `RETRIEVAL_LOG_RETENTION_DAYS` | 90     | 召回日志保留天数                       |

---

## 十、验收标准（MVP可交付）

| 编号  | 功能                  | 验收标准                                          |
|:--- |:------------------- |:--------------------------------------------- |
| 1   | **登录**              | 预置账号（admin/employee）可成功登录并获取JWT，不同角色看到不同菜单    |
| 2   | **文档上传**            | 管理员上传一个5页的Word文档，系统成功分块（约10-15块）并存入Milvus     |
| 3   | **知识问答**            | 员工提问文档内问题（如“年假几天？”），系统P50 3秒内、P95 8秒内返回正确回答；员工端不展示召回来源 |
| 4   | **员工历史**            | 员工在个人中心能看到自己过去的所有对话记录（最近20条）                  |
| 5   | **管理员看板-对话**        | 管理员能看到所有员工的对话列表，点击可查看详情                       |
| 6   | **管理员看板-召回日志**      | 管理员能看到每一条问答的检索详情（召回了哪些chunk、相似度分数、耗时）         |
| 7   | **管理员看板-统计**        | 管理员能看到总Token消耗、人均消耗、文档引用排行                    |
| 8   | **System Prompt编辑** | 管理员修改Prompt后，新对话立即生效（1分钟内）                    |
| 9   | **零召回处理**           | 当rerank Top4均低于0.55时，系统明确返回“知识库无相关内容，请咨询有关人员。”，不会编造答案 |

---

## 十一、开发阶段划分（Codex任务分解）

| 阶段                 | 周期        | 核心任务                                                              | 产出                             |
|:------------------ |:--------- |:----------------------------------------------------------------- |:------------------------------ |
| **Phase 1: 基础设施**  | Day 1-2   | docker-compose配置、环境变量、PostgreSQL表创建（init.sql/seed.sql）、Milvus Lite Collection初始化脚本 | 数据库就绪，DBeaver可连接查看；Milvus Collection可初始化 |
| **Phase 2: 后端骨架**  | Day 3-4   | FastAPI路由结构、JWT认证中间件、用户模型、配置文件                                    | `/auth/login` 可返回Token         |
| **Phase 3: 文档处理**  | Day 5-6   | Word/MD解析、分块逻辑、BGE API接入、Milvus写入                                 | 管理员可上传文档并入库                    |
| **Phase 4: RAG引擎** | Day 7-9   | LangGraph状态机（retrieve→generate→log）、DeepSeek API接入、检索+生成全流程       | `/chat` 接口可返回带引用的回答            |
| **Phase 5: 日志与监控** | Day 10-11 | retrieval_logs写入、统计聚合查询、Token记录                                   | `/admin/retrieval-logs` 返回完整日志 |
| **Phase 6: 前端开发**  | Day 12-15 | React页面（登录、员工聊天、管理员看板）、API联调                                      | 端到端可演示                         |
| **Phase 7: 测试与交付** | Day 16    | 端到端测试、Bug修复、文档整理                                                  | MVP可交付版本                       |

---

## 附录A：预置账号数据

| 邮箱                   | 角色       | 姓名    | 密码     |
|:-------------------- |:-------- |:----- |:------ |
| admin@company.com    | admin    | 系统管理员 | 123456 |
| zhangsan@company.com | employee | 张三    | 123456 |
| lisi@company.com     | employee | 李四    | 123456 |
| wangwu@company.com   | employee | 王五    | 123456 |

（密码使用bcrypt哈希存储，`seed.sql`中提供预生成哈希值）

---

## 附录B：默认System Prompt模板

```
你是一个专业的企业客服助手，名为"小企"。
你的职责是根据提供的知识库片段，准确回答员工关于公司政策、流程、福利等问题。

核心规则:
1. 只基于下方「知识库片段」回答，严禁编造不存在的信息。
2. 如果知识库片段不足以回答，请明确回复："根据现有知识库，我无法回答这个问题，请联系HR或管理员。"
3. 不要在回答中展示文档来源、召回排名或chunk编号。
4. 语气: 专业、亲和、简洁。
5. 如果员工问及个人隐私数据（如工资、绩效），请引导其联系HR。

知识库片段:
{retrieved_chunks}

对话历史:
{chat_history}

员工提问: {user_query}
```

---

**文档版本**：V1.1  
**最后更新**：2026-08-02  



