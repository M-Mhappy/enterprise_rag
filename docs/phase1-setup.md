# 阶段一：基础设施

本阶段用于准备企业智能客服助手 MVP 的本地基础设施：

- PostgreSQL 16.4：存储用户、对话、RAG 日志、Prompt 配置和 Token 用量。
- Redis 7.4：缓存短期 System Prompt。
- Milvus Lite：初始化文档分块向量集合。

## 启动 PostgreSQL 和 Redis

```powershell
docker compose up -d
```

默认本地连接配置：

- PostgreSQL 地址：`localhost`
- PostgreSQL 端口：`5432`
- 数据库：`enterprise_copilot`
- 用户：`enterprise`
- 密码：`enterprise_dev_password`
- Redis 地址：`redis://localhost:6379/0`

预置登录账号的密码均为 `123456`。

## 后端环境变量

Phase 2 引入后端后，从 `backend/.env.example` 复制生成 `backend/.env`。

Phase 1 阶段只需要确认本地默认配置和 `docker-compose.yml` 保持一致。

## 初始化 Milvus Lite

安装后端依赖后执行：

```powershell
cd backend
& 'C:\Users\Arter\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m scripts.init_milvus
```

集合名称为 `enterprise_copilot_chunks`，保存以下字段：

- `doc_id`
- `doc_name`
- `section_path`
- `chunk_index`
- `chunk_text`
- `embedding`
- `metadata`

初始化脚本会优先尝试配置的 `HNSW` 索引；如果当前 Milvus Lite 运行环境不支持，则回退为 `FLAT` 索引。
