# Phase 3 Documents

Phase 3 adds document ingestion for administrators:

- `POST /api/v1/admin/documents`
- `GET /api/v1/admin/documents`
- `DELETE /api/v1/admin/documents/{doc_id}`

The ingestion flow is:

1. Validate `.md` or `.docx`.
2. Save the file under `backend/uploads/{year}/{month}/`.
3. Parse plain text and keep heading paths as `section_path`.
4. Split text into chunks using `CHUNK_SIZE` and `CHUNK_OVERLAP`.
5. Generate embeddings.
6. Insert chunks into Milvus Lite.
7. Store metadata in PostgreSQL `documents`.

## Embeddings

When `SILICONFLOW_API_KEY` is set, the backend calls the configured SiliconFlow embedding endpoint with `BAAI/bge-m3`.

In `development`, if `SILICONFLOW_API_KEY` is empty, the backend uses deterministic local hash embeddings so the upload flow can be exercised without paid or external API access. Responses expose this as:

```json
{ "embedding_provider": "local-dev" }
```

Set `SILICONFLOW_API_KEY` before real retrieval-quality testing.

## Smoke Test

```powershell
$base = 'http://127.0.0.1:8000'

$login = Invoke-RestMethod `
  -Method Post `
  -Uri "$base/api/v1/auth/login" `
  -ContentType 'application/json' `
  -Body (@{ email = 'admin@company.com'; password = '123456' } | ConvertTo-Json)

$headers = @{ Authorization = "Bearer $($login.access_token)" }

$upload = Invoke-RestMethod `
  -Method Post `
  -Uri "$base/api/v1/admin/documents" `
  -Headers $headers `
  -Form @{ file = Get-Item -LiteralPath '..\data\hr\员工手册.md' }

Invoke-RestMethod -Uri "$base/api/v1/admin/documents" -Headers $headers
Invoke-RestMethod -Method Delete -Uri "$base/api/v1/admin/documents/$($upload.doc_id)" -Headers $headers
```

## Milvus Lite Note

Milvus Lite uses a local file lock. Only one process should open `backend/milvus_data/enterprise_copilot.db` at a time. If the API server is running, do not inspect the same Milvus Lite database from a separate Python process.
