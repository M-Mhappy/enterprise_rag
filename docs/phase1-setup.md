# Phase 1 Setup

This phase prepares local infrastructure for the Enterprise Copilot MVP:

- PostgreSQL 16.4 for users, conversations, RAG logs, prompt config, and token usage.
- Redis 7.4 for short-lived system prompt cache.
- Milvus Lite collection initialization for document chunks.

## Start PostgreSQL and Redis

```powershell
docker compose up -d
```

Default local connection settings:

- PostgreSQL host: `localhost`
- PostgreSQL port: `5432`
- Database: `enterprise_copilot`
- User: `enterprise`
- Password: `enterprise_dev_password`
- Redis URL: `redis://localhost:6379/0`

Seeded login accounts all use password `123456`.

## Backend Environment

Create `backend/.env` from `backend/.env.example` when the backend is introduced in Phase 2.
For Phase 1, the important local defaults are already aligned with `docker-compose.yml`.

## Initialize Milvus Lite

After installing backend dependencies, run:

```powershell
cd backend
& 'C:\Users\Arter\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m scripts.init_milvus
```

The collection is named `enterprise_copilot_chunks`. It stores:

- `doc_id`
- `doc_name`
- `section_path`
- `chunk_index`
- `chunk_text`
- `embedding`
- `metadata`

The script first tries the configured `HNSW` index and falls back to `FLAT` if the current Milvus Lite runtime does not support that index.
