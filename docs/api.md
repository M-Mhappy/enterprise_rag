# API 文档

本文档维护前后端核心接口、调用关系、请求字段和响应字段。新增、删除或修改接口时，必须同步更新本文档。

后端基础地址：

```text
http://127.0.0.1:8000/api/v1
```

前端默认 API 基础地址定义在：

```text
frontend/src/lib/api.js
```

## 1. 前后端调用关系

```text
Login.jsx
  -> POST /auth/login
  -> GET /auth/me

EmployeeChat.jsx
  -> GET /chat/history
  -> GET /chat/history/{conversation_id}
  -> POST /chat

AdminDashboard.jsx
  -> GET /admin/documents
  -> POST /admin/documents
  -> DELETE /admin/documents/{doc_id}
  -> GET /admin/retrieval-logs
  -> GET /admin/retrieval-stats
  -> GET /admin/tokens
  -> GET /admin/token-usage-logs
  -> GET /admin/conversations
  -> GET /admin/conversations/{conversation_id}
  -> GET /admin/system-prompt
  -> PUT /admin/system-prompt

DocumentUploader.jsx
  -> POST /admin/documents
```

权限关系：

- 公开接口：`/auth/login`
- 登录用户接口：`/auth/me`
- 员工接口：`/chat/*`
- 管理员接口：`/admin/*`

所有非公开接口都需要请求头：

```http
Authorization: Bearer <access_token>
```

## 2. 认证接口

### `POST /api/v1/auth/login`

用途：用户登录，返回 JWT。

前端调用：

- `frontend/src/lib/api.js`
- `frontend/src/pages/Login.jsx`

请求体：

```json
{
  "email": "admin@company.com",
  "password": "123456"
}
```

响应字段：

```json
{
  "access_token": "...",
  "token_type": "bearer",
  "user_id": 1,
  "role": "admin"
}
```

### `GET /api/v1/auth/me`

用途：校验登录态并返回当前用户信息。

前端调用：

- `frontend/src/hooks/useAuth.js`

响应核心字段：

```json
{
  "id": 1,
  "email": "admin@company.com",
  "role": "admin",
  "full_name": "系统管理员",
  "is_active": true
}
```

## 3. 员工问答接口

### `POST /api/v1/chat`

用途：员工提问，执行 RAG 检索和生成。

前端调用：

- `frontend/src/pages/EmployeeChat.jsx`

请求体：

```json
{
  "question": "年假几天？",
  "conversation_id": 1
}
```

字段说明：

- `question`：必填，用户问题。
- `conversation_id`：可选。为空时创建新对话；传入时继续已有对话。

响应字段：

```json
{
  "answer": "...",
  "citations": [
    {
      "doc_id": 5,
      "doc_name": "员工手册.md",
      "section_path": "员工手册 > 第四章 假期管理 > 4.1 年休假",
      "chunk_index": 11
    }
  ],
  "conversation_id": 1,
  "tokens_used": {
    "input": 632,
    "output": 208
  },
  "retrieval": {
    "hit_count": 3,
    "context_chunk_count": 5,
    "section_expansion_count": 2,
    "top1_score": 0.6725,
    "avg_score": 0.6092,
    "is_zero_hit": false,
    "score_threshold": 0.4,
    "embedding_latency_ms": 188,
    "retrieval_latency_ms": 341,
    "embedding_provider": "siliconflow"
  }
}
```

后端处理关系：

```text
/chat
  -> rag_engine.run_chat
  -> prepare：创建/读取对话，加载历史，读取 System Prompt
  -> retrieve：SiliconFlow embedding + Milvus 搜索
  -> generate/no_knowledge：调用 DeepSeek 或返回知识不足
  -> log_metrics：写 messages、retrieval_logs、token_usage_logs
```

注意：

- `TOP_K=3`。
- `hit_count` 表示原始向量检索命中数，通常不超过 `TOP_K`。
- `context_chunk_count` 表示实际送入 LLM 的上下文 chunk 数；命中超长小节分段时可能大于 `hit_count`。
- `section_expansion_count` 表示通过同一 `doc_id + section_path` 补充召回的 chunk 数。
- `score_threshold=0.4`。
- `top1_score < 0.4` 时视为零召回。
- 当前版本固定使用 SiliconFlow embedding。
- 缺少 `SILICONFLOW_API_KEY` 时，接口会在 embedding 阶段失败。

### `GET /api/v1/chat/history`

用途：获取当前员工的对话列表。

前端调用：

- `frontend/src/pages/EmployeeChat.jsx`

查询参数：

- `limit`：默认 `20`，范围 `1-100`
- `offset`：默认 `0`

响应字段：

```json
{
  "conversations": [
    {
      "id": 1,
      "title": "年假几天？",
      "created_at": "...",
      "updated_at": "..."
    }
  ]
}
```

### `GET /api/v1/chat/history/{conversation_id}`

用途：获取当前员工某个对话内的消息。

前端调用：

- `frontend/src/pages/EmployeeChat.jsx`

响应字段：

```json
{
  "messages": [
    {
      "id": 1,
      "role": "user",
      "content": "年假几天？",
      "citations": [],
      "input_tokens": 0,
      "output_tokens": 0,
      "created_at": "..."
    }
  ]
}
```

## 4. 管理员文档接口

### `POST /api/v1/admin/documents`

用途：上传知识文档，完成解析、分块、embedding 和 Milvus 写入。

前端调用：

- `frontend/src/components/DocumentUploader.jsx`
- `frontend/src/pages/AdminDashboard.jsx`

请求类型：

```text
multipart/form-data
```

字段：

- `file`：必填，支持 `.md` 或 `.docx`

响应字段：

```json
{
  "doc_id": 5,
  "filename": "员工手册.md",
  "chunk_count": 23,
  "embedding_provider": "siliconflow"
}
```

后端处理关系：

```text
/admin/documents
  -> document_ingestion.ingest_document
  -> storage.save_upload_file
  -> document_parser.parse_document
  -> chunker.chunk_blocks
  -> embedding.embed_texts
  -> milvus_client.insert_document_chunks
  -> repositories.documents.create_document
```

切分标准：

- Markdown 使用 `#` 作为文档标题，`##` 作为大标题，`###` 作为小标题。
- Word 使用 `标题 1` / `Heading 1` 作为文档标题，`标题 2` / `Heading 2` 作为大标题，`标题 3` / `Heading 3` 作为小标题。
- chunk 文本写入向量库前会拼入标题路径：`标题路径：文档标题 > 大标题 > 小标题`。
- 同一小标题下正文超过 `CHUNK_SIZE` 时，按句末标点继续拆分，并记录 `section_part_index` / `section_part_count`。
- `CHUNK_OVERLAP` 不再使用。

召回扩展规则：

- 向量检索仍固定取 `TOP_K=3`。
- 若命中 chunk 的 `section_part_count > 1`，后端会按同一 `doc_id + section_path` 查询该小节其他分段，并一起放入 LLM 上下文。
- 零召回判断、`top1_score` 和 `avg_score` 只按原始向量命中计算，不按扩展片段计算。
- 扩展片段在 `retrieved_chunks` 中标记 `retrieval_source=section_expansion`。

### `GET /api/v1/admin/documents`

用途：查看所有文档。

响应核心字段：

```json
[
  {
    "id": 5,
    "filename": "...",
    "original_filename": "员工手册.md",
    "chunk_count": 23,
    "status": "active",
    "uploaded_by": 1,
    "created_at": "...",
    "updated_at": "..."
  }
]
```

### `DELETE /api/v1/admin/documents/{doc_id}`

用途：删除文档，同时删除对应 Milvus 向量和本地上传文件。

响应：

```json
{
  "status": "deleted"
}
```

## 5. 管理员监控接口

### `GET /api/v1/admin/retrieval-logs`

用途：分页查看每次问答的检索召回详情。

前端调用：

- `frontend/src/pages/AdminDashboard.jsx`
- `frontend/src/components/RetrievalLogTable.jsx`

查询参数：

- `page`：默认 `1`
- `page_size`：默认 `20`
- `start_date`：可选，格式 `YYYY-MM-DD`
- `end_date`：可选，格式 `YYYY-MM-DD`
- `user_id`：可选
- `min_score`：可选，范围 `0-1`
- `only_zero_hits`：可选，布尔值

响应核心字段：

```json
{
  "logs": [
    {
      "id": 1,
      "conversation_id": 1,
      "message_id": 2,
      "user_id": 2,
      "query_text": "年假几天？",
      "retrieved_chunks": [],
      "hit_count": 3,
      "top1_score": 0.6725,
      "avg_score": 0.6092,
      "score_threshold": 0.4,
      "is_zero_hit": false,
      "embedding_latency_ms": 188,
      "retrieval_latency_ms": 341,
      "created_at": "..."
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

`retrieved_chunks` 中单个 chunk 的核心字段：

```json
{
  "chunk_id": "450359962737049600",
  "doc_id": 5,
  "doc_name": "员工手册.md",
  "section_path": "员工手册 > 第四章 假期管理 > 4.1 年休假",
  "chunk_index": 11,
  "section_part_index": 0,
  "section_part_count": 2,
  "chunk_text": "标题路径：员工手册 > 第四章 假期管理 > 4.1 年休假\n内容：\n...",
  "similarity_score": 0.6725,
  "rank": 1,
  "retrieval_source": "vector"
}
```

### `GET /api/v1/admin/retrieval-stats`

用途：查看召回质量统计。

查询参数：

- `days`：默认 `7`，范围 `1-90`

响应字段：

```json
{
  "days": 7,
  "total_queries": 10,
  "zero_hit_count": 1,
  "zero_hit_rate": 0.1,
  "avg_top1_score": 0.6725,
  "avg_embedding_latency_ms": 188,
  "avg_retrieval_latency_ms": 341,
  "avg_total_latency_ms": 529,
  "top_documents": [
    {
      "doc_id": 5,
      "doc_name": "员工手册.md",
      "hit_count": 3
    }
  ]
}
```

### `GET /api/v1/admin/top-documents`

用途：查看文档命中排行。

查询参数：

- `limit`：默认 `10`，范围 `1-50`
- `days`：默认 `30`，范围 `1-90`

说明：只统计非零召回记录。

### `GET /api/v1/admin/tokens`

用途：查看 Token 汇总和按用户聚合的 Token 消耗。

查询参数：

- `start_date`：可选，格式 `YYYY-MM-DD`
- `end_date`：可选，格式 `YYYY-MM-DD`

响应字段：

```json
{
  "start_date": null,
  "end_date": null,
  "input_tokens": 632,
  "output_tokens": 208,
  "total_tokens": 840,
  "call_count": 1,
  "per_user": [
    {
      "user_id": 2,
      "email": "zhangsan@company.com",
      "full_name": "张三",
      "input_tokens": 632,
      "output_tokens": 208,
      "total_tokens": 840,
      "call_count": 1
    }
  ]
}
```

### `GET /api/v1/admin/token-usage-logs`

用途：查看每次模型调用明细。

查询参数：

- `page`
- `page_size`
- `start_date`
- `end_date`
- `user_id`

响应核心字段：

```json
{
  "logs": [
    {
      "id": 1,
      "user_id": 2,
      "conversation_id": 1,
      "message_id": 2,
      "provider": "deepseek",
      "model_name": "deepseek-v4-flash",
      "call_type": "chat_completion",
      "input_tokens": 632,
      "output_tokens": 208,
      "total_tokens": 840,
      "estimated_cost": null,
      "metadata": {},
      "created_at": "..."
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

## 6. 管理员对话接口

### `GET /api/v1/admin/conversations`

用途：管理员查看所有员工对话列表。

查询参数：

- `user_id`：可选
- `limit`：默认 `20`
- `offset`：默认 `0`

响应核心字段：

```json
{
  "conversations": [
    {
      "id": 1,
      "user_id": 2,
      "user_email": "zhangsan@company.com",
      "user_full_name": "张三",
      "title": "年假几天？",
      "created_at": "...",
      "updated_at": "..."
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

### `GET /api/v1/admin/conversations/{conversation_id}`

用途：管理员查看某个对话的原始消息。

说明：MVP 阶段管理员可查看原文，暂不做脱敏。

## 7. 管理员 Prompt 接口

### `GET /api/v1/admin/system-prompt`

用途：查看当前 System Prompt。

响应字段：

```json
{
  "prompt_text": "...",
  "version": 1,
  "updated_by": 1,
  "updated_at": "..."
}
```

### `PUT /api/v1/admin/system-prompt`

用途：更新 System Prompt，并清除 Redis Prompt 缓存。

请求体：

```json
{
  "prompt_text": "新的 Prompt 文本"
}
```

响应字段：

```json
{
  "status": "updated",
  "version": 2
}
```

后端处理关系：

```text
/admin/system-prompt
  -> prompt_config.update_cached_system_prompt
  -> repositories.system_prompt.update_system_prompt
  -> redis.delete(PROMPT_CACHE_KEY)
```

## 8. 数据库关系

核心关系：

```text
users.id
  -> conversations.user_id
  -> retrieval_logs.user_id
  -> token_usage_logs.user_id
  -> token_usage_daily.user_id

conversations.id
  -> messages.conversation_id
  -> retrieval_logs.conversation_id
  -> token_usage_logs.conversation_id

messages.id
  -> retrieval_logs.message_id
  -> token_usage_logs.message_id

documents.id
  -> Milvus chunk metadata.doc_id
  -> citations[].doc_id
  -> retrieved_chunks[].doc_id
```

重要表：

- `users`：账号、角色、启用状态。
- `documents`：上传文件元数据、分块数量、状态。
- `conversations`：员工对话。
- `messages`：用户/助手消息、引用、Token。
- `retrieval_logs`：召回 chunk、相似度、耗时、零召回标记。
- `system_prompt_config`：Prompt 文本和版本。
- `token_usage_logs`：每次模型调用。
- `token_usage_daily`：每日聚合用量。

## 9. 接口变更检查清单

修改接口时同步检查：

- 后端路由：`backend/app/api/v1/*`
- 后端 schema：`backend/app/schemas/*`
- 后端 repository/service 返回字段
- 前端 API 调用：`frontend/src/lib/api.js`
- 前端页面使用字段：`frontend/src/pages/*`
- 本文档：`docs/api.md`

修改后建议验证：

- 登录：`POST /auth/login`
- 员工问答：`POST /chat`
- 员工历史：`GET /chat/history`
- 管理员文档列表：`GET /admin/documents`
- 管理员召回日志：`GET /admin/retrieval-logs`
- 管理员 Token 明细：`GET /admin/token-usage-logs`
