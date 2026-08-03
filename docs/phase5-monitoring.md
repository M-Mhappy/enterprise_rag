# Phase 5 Admin Monitoring

Phase 5 adds the admin-side monitoring APIs for retrieval quality, token usage, prompt management, and raw conversation review.

## Endpoints

All endpoints require `Authorization: Bearer <admin token>`.

- `GET /api/v1/admin/retrieval-logs`
  - query: `page`, `page_size`, `start_date`, `end_date`, `user_id`, `min_score`, `only_zero_hits`
  - returns paged per-question retrieval logs, including retrieved chunks, similarity scores, zero-hit flag, and embedding/retrieval latency
- `GET /api/v1/admin/retrieval-stats`
  - query: `days`
  - returns total queries, zero-hit count/rate, average top1 score, average latency, and top documents
- `GET /api/v1/admin/top-documents`
  - query: `limit`, `days`
  - returns document hit ranking from non-zero-hit retrievals only
- `GET /api/v1/admin/tokens`
  - query: `start_date`, `end_date`
  - returns total input/output tokens, total calls, and per-user token totals
- `GET /api/v1/admin/token-usage-logs`
  - query: `page`, `page_size`, `start_date`, `end_date`, `user_id`
  - returns each model call detail
- `GET /api/v1/admin/conversations`
  - query: `user_id`, `limit`, `offset`
  - returns all employee conversations for MVP admin review
- `GET /api/v1/admin/conversations/{conversation_id}`
  - returns conversation metadata plus raw messages
- `GET /api/v1/admin/system-prompt`
  - returns current prompt text, version, updater, and update time
- `PUT /api/v1/admin/system-prompt`
  - body: `{ "prompt_text": "..." }`
  - increments prompt version and clears Redis prompt cache

## Verified Smoke Test

Using existing real-model chat data:

- `GET /admin/retrieval-logs?page=1&page_size=5`: `200`
- `GET /admin/retrieval-stats?days=7`: `200`
  - `total_queries=2`
  - `zero_hit_count=1`
  - `zero_hit_rate=0.5`
  - `top_documents=[员工手册.md]`
- `GET /admin/top-documents?limit=5`: `200`
  - only non-zero-hit documents are counted
- `GET /admin/tokens`: `200`
  - `input_tokens=632`
  - `output_tokens=256`
  - `total_tokens=888`
  - `call_count=1`
- `GET /admin/token-usage-logs?page=1&page_size=5`: `200`
  - latest log: `provider=deepseek`, `model_name=deepseek-v4-flash`, `call_type=chat_completion`
- `GET /admin/conversations?limit=5`: `200`
- `GET /admin/conversations/2`: `200`
- `GET /admin/system-prompt`: `200`

The implementation intentionally keeps the MVP simple: admins can view raw conversation text, and there is no masking or fine-grained audit role yet.
