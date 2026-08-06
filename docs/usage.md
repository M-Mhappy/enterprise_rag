# 企业智能客服助手使用文档

本文档面向本地开发和 MVP 演示，说明如何启动 Docker 基础设施、后端 API 和前端页面。

## 1. 运行环境

- Windows
- PowerShell 7：`C:\Program Files\PowerShell\7\pwsh.exe`
- Docker Desktop
- Node.js 20+
- Python 3.12，或使用本项目已创建的 `backend/.venv`

默认端口：

| 服务         | 地址                           |
| ---------- | ---------------------------- |
| 前端         | `http://127.0.0.1:5173`      |
| 后端 API     | `http://127.0.0.1:8000`      |
| Swagger    | `http://127.0.0.1:8000/docs` |
| PostgreSQL | `localhost:5432`             |
| Redis      | `localhost:6379`             |

测试账号：

| 角色  | 邮箱                     | 密码       |
| --- | ---------------------- | -------- |
| 管理员 | `admin@company.com`    | `123456` |
| 员工  | `zhangsan@company.com` | `123456` |

## 2. 配置环境变量

项目有两类环境变量：

- 根目录 `.env`：Docker Compose 使用，配置 PostgreSQL / Redis 端口和账号。
- `backend/.env`：后端使用，配置数据库、Redis、DeepSeek、SiliconFlow、Milvus Lite 等。

首次运行可以复制模板：

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag
Copy-Item -LiteralPath .\.env.example -Destination .\.env -Force
Copy-Item -LiteralPath .\backend\.env.example -Destination .\backend\.env -Force
```

然后编辑 `backend/.env`，填入真实模型密钥：

```env
DEEPSEEK_API_KEY=你的 DeepSeek Key
SILICONFLOW_API_KEY=你的 SiliconFlow Key
DEEPSEEK_MODEL=deepseek-v4-flash
EMBEDDING_MODEL=BAAI/bge-m3
MILVUS_LITE_URI=./milvus_data/enterprise_copilot.db
```

注意：不要把真实 key 写进 `backend/.env.example`。`backend/.env` 已被 `.gitignore` 忽略。

## 3. 启动 Docker 基础设施

Docker 只负责 PostgreSQL 和 Redis；Milvus 使用本地 Milvus Lite 文件，不需要单独 Docker 容器。

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag
docker compose up -d
```

查看状态：

```powershell
docker compose ps
```

正常情况下应看到：

- `enterprise_copilot_postgres` 为 `healthy`
- `enterprise_copilot_redis` 为 `healthy`

查看日志：

```powershell
docker compose logs postgres
docker compose logs redis
```

停止 Docker 服务：

```powershell
docker compose down
```

如果需要清空数据库和 Redis 数据，执行：

```powershell
docker compose down -v
docker compose up -d
```

`down -v` 会删除 Docker volume，数据库会重新执行 `init.sql` 和 `seed.sql`。

## 4. 启动后端

进入后端目录：

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag\backend
```

如果已经有 `.venv`，直接安装或更新依赖：

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

如果没有 `.venv`，先创建虚拟环境。可使用本机 Python，或在 Codex 环境中使用 bundled Python：

```powershell
& 'C:\Users\Arter\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

启动后端 API：

```powershell
.\run.ps1
```

`run.ps1` 会固定使用当前 `backend/.venv` 中的 Python，并以 `--reload` 模式启动后端，开发时修改代码会自动重启。

健康检查：

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/health
```

返回：

```json
{ "status": "ok" }
```

如果在 Codex 沙箱环境中测试真实 DeepSeek / SiliconFlow 调用，需要用允许网络访问的方式启动后端，否则聊天时可能出现：

```text
Embedding API request failed: ConnectError
```

## 5. 初始化或确认 Milvus Lite

Milvus Lite 数据文件默认位于：

```text
backend/milvus_data/enterprise_copilot.db
```

通常后端上传文档时会自动确保 collection 存在。也可以手动初始化：

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag\backend
& .\.venv\Scripts\python.exe .\scripts\init_milvus.py
```

注意：Milvus Lite 本地文件同一时间不要被多个 Python 进程同时检查或写入。后端运行时，不要再启动另一个脚本去直接连接同一个 Milvus Lite 文件。

### 5.1 查看 Milvus Lite 中的原始 chunk

如果要从后端直接查看向量数据库里存入的 `chunk_text` 或 `structure_text`，先停止正在运行的后端进程，再按需执行下面的只读检查命令。两个 collection 分开看，默认每次只显示 10 条。

查看正文 chunk collection 的 `chunk_text`：

```powershell
& .\.venv\Scripts\python.exe -c "from app.core.milvus_client import fetch_all_chunks; import json; print(json.dumps(fetch_all_chunks(limit=10), ensure_ascii=False, indent=2))"
```

查看结构索引 collection 的 `structure_text`：

```powershell
& .\.venv\Scripts\python.exe -c "from app.core.config import settings; from app.core.milvus_client import get_milvus_client, close_milvus_client; import json; client = get_milvus_client(); rows = []; collection = settings.milvus_structure_collection; exists = client.has_collection(collection); client.load_collection(collection) if exists else None; rows = client.query(collection_name=collection, filter='doc_id >= 0', output_fields=['id', 'doc_id', 'doc_name', 'section_path', 'chunk_index', 'structure_text', 'chunk_text', 'metadata'], limit=10) if exists else []; close_milvus_client(); print(json.dumps(rows, ensure_ascii=False, indent=2))"
```

如果输出仍然太多，可以把 `limit=10` 改小；如果要查看更多，可以把 `limit=10` 改大。

## 6. 启动前端

进入前端目录：

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag\frontend
```

首次运行安装依赖：

```powershell
npm install
```

启动开发服务器：

```powershell
npm run dev
```

访问：

```text
http://127.0.0.1:5173
```

生产构建验证：

```powershell
npm run build
```

## 7. 推荐启动顺序

日常开发建议开三个 PowerShell 7 终端。

终端 1：Docker

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag
docker compose up -d
docker compose ps
```

终端 2：后端

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag\backend
.\run.ps1
```

终端 3：前端

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag\frontend
npm run dev
```

然后打开：

```text
http://127.0.0.1:5173
```

## 8. 基本使用流程

### 管理员上传文档

1. 使用 `admin@company.com / 123456` 登录。
2. 进入“管理员看板”。
3. 打开“文档”页。
4. 上传 `.md` 或 `.docx` 文件。
5. 上传成功后，后端会完成解析、分块、embedding 和 Milvus 写入。

示例文档目录：

```text
data/hr/员工手册.md
data/hr/薪酬福利制度.md
data/finance/报销与差旅政策.md
data/it/IT使用规范.md
```

### 员工提问

1. 使用 `zhangsan@company.com / 123456` 登录。
2. 进入“员工问答”。
3. 输入问题，例如：

```text
年假几天？
那试用期多久？
报销需要哪些材料？
```

回答会包含：

- 答案正文

员工端只展示回答内容，不展示文档来源、召回排名或检索指标。

### 管理员查看监控

管理员看板包含：

- 统计：总查询、零召回率、平均 Top1、Token 总量、文档引用排行
- 文档：上传/删除知识文档
- 召回：查看每次问答的 structure collection 排名、chunk collection dense 排名、融合分、是否注入 LLM 和耗时
- Token：查看每次模型调用明细
- 对话：查看员工原始对话
- Prompt：查看和修改 System Prompt

## 9. 常见问题

### 9.1 前端提示 `Failed to fetch`

优先检查后端是否还在运行：

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/health
```

如果后端没响应，重新启动后端。

如果后端响应正常，再看后端终端日志。常见原因：

- 后端没有网络权限，无法访问 SiliconFlow / DeepSeek。
- Milvus Lite 连接异常。当前代码已复用进程级 `MilvusClient`，连续多轮聊天应正常。
- 后端抛出未处理异常，日志里会显示 traceback。

### 9.2 聊天提示 `Embedding API request failed: ConnectError`

说明后端进程无法访问 SiliconFlow。

检查：

- `backend/.env` 是否配置了 `SILICONFLOW_API_KEY`
- 当前网络是否能访问 `https://api.siliconflow.cn/v1`
- 如果在 Codex 中运行，后端启动命令是否获得了网络权限

### 9.3 问答一直返回“知识库无相关内容，请咨询有关人员。”

可能原因：

- 没有上传文档
- 历史文档不是使用 SiliconFlow embedding 上传的，向量模型不一致
- 融合排序 Top3 的 `final_score` 均不大于阈值 `FINAL_SCORE_THRESHOLD=0.5`

建议：

1. 确认 `backend/.env` 已配置 `SILICONFLOW_API_KEY`。
2. 删除历史旧文档，并用管理员重新上传测试文档。
3. 再用员工账号提问。

### 9.4 多轮对话没有接上上下文

检查前端请求是否继续携带同一个 `conversation_id`。为空会创建新会话窗口；传入已有 `conversation_id` 才会读取该窗口的历史消息。

### 9.5 Docker 端口占用

如果 PostgreSQL 或 Redis 端口被占用，可以修改根目录 `.env`：

```env
POSTGRES_PORT=5433
REDIS_PORT=6380
```

同时需要同步修改 `backend/.env` 的连接地址，例如：

```env
DATABASE_URL=postgresql+asyncpg://enterprise:enterprise_dev_password@localhost:5433/enterprise_copilot
REDIS_URL=redis://localhost:6380/0
```

### 9.6 前端端口占用

默认前端端口是 `5173`。如果端口被占用，可临时指定其他端口：

```powershell
npm run dev -- --port 5174
```

后端 CORS 当前允许 `http://localhost:5173` 和 `http://127.0.0.1:5173`。如果改端口，需要同步更新后端 CORS 配置。

## 10. 停止服务

停止前端和后端：

- 在对应终端按 `Ctrl+C`

停止 Docker：

```powershell
cd C:\Users\Arter\Desktop\rag\enterprise-rag
docker compose down
```

## 11. 快速检查清单

启动前确认：

- Docker Desktop 已启动
- `docker compose ps` 中 PostgreSQL / Redis 为 `healthy`
- `backend/.env` 已配置真实 DeepSeek / SiliconFlow key
- 后端健康检查返回 `{ "status": "ok" }`
- 前端 `npm run dev` 已启动

演示前确认：

- 管理员能登录
- 已上传至少一份文档
- 员工提问“年假几天？”能返回答案正文
- 管理员看板能看到召回日志和 Token 调用明细
