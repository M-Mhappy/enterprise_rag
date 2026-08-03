# Phase 4 RAG Chat

Phase 4 adds the employee chat flow:

- `POST /api/v1/chat`
- `GET /api/v1/chat/history`
- `GET /api/v1/chat/history/{conversation_id}`

The LangGraph flow is:

```text
prepare -> retrieve -> check
  -> generate -> log_metrics -> END
  -> no_knowledge -> log_metrics -> END
```

Retrieval uses:

- `TOP_K=3`
- `RETRIEVAL_SCORE_THRESHOLD=0.4`
- Milvus Lite collection `enterprise_copilot_chunks`
- local Milvus Lite path configured by `MILVUS_LITE_URI`

Generation uses DeepSeek when `DEEPSEEK_API_KEY` is configured.

## Environment

The backend reads environment files from both locations:

- project root `.env`
- `backend/.env`

For real retrieval and generation, create one of those files with:

```env
DEEPSEEK_API_KEY=...
SILICONFLOW_API_KEY=...
DEEPSEEK_MODEL=deepseek-v4-flash
EMBEDDING_MODEL=BAAI/bge-m3
MILVUS_LITE_URI=./milvus_data/enterprise_copilot.db
```

When `SILICONFLOW_API_KEY` is empty in development, document upload and query embedding use deterministic `local-dev` hash embeddings. This is useful for structural smoke tests but not for retrieval quality.

Use `MILVUS_LITE_URI` instead of `MILVUS_URI`. `MILVUS_URI` can be interpreted by `pymilvus` during import as a remote server URI, which breaks local Lite paths such as `./milvus_data/enterprise_copilot.db`.

## Smoke Test

```powershell
$base = 'http://127.0.0.1:8000'

$employee = Invoke-RestMethod `
  -Method Post `
  -Uri "$base/api/v1/auth/login" `
  -ContentType 'application/json' `
  -Body (@{ email = 'zhangsan@company.com'; password = '123456' } | ConvertTo-Json)

$headers = @{ Authorization = "Bearer $($employee.access_token)" }

Invoke-RestMethod `
  -Method Post `
  -Uri "$base/api/v1/chat" `
  -Headers $headers `
  -ContentType 'application/json' `
  -Body (@{ question = '年假几天？' } | ConvertTo-Json)
```

If the active documents were uploaded with `local-dev` embeddings, upload them again after setting `SILICONFLOW_API_KEY` so stored vectors and query vectors come from the same model.

## Verified Real-Model Run

With `DEEPSEEK_API_KEY` and `SILICONFLOW_API_KEY` configured in ignored `backend/.env`:

- uploaded `data/hr/员工手册.md`
- `embedding_provider`: `siliconflow`
- uploaded chunks: `23`
- employee question: `年假几天？`
- retrieval: `hit_count=3`, `top1_score=0.6722`, `avg_score=0.6093`, `score_threshold=0.4`, `is_zero_hit=false`
- token log: `provider=deepseek`, `model_name=deepseek-v4-flash`, `input_tokens=632`, `output_tokens=256`, `call_type=chat_completion`

The chat and upload APIs map upstream embedding or LLM request failures to `502 Bad Gateway`.
