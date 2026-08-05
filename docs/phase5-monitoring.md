# 阶段五：管理员监控

本阶段新增管理员侧监控接口，用于查看检索质量、Token 消耗、Prompt 配置和员工原始对话。

## 接口

所有接口都需要 `Authorization: Bearer <admin token>`。

- `GET /api/v1/admin/retrieval-logs`
  - 查询参数：`page`、`page_size`、`start_date`、`end_date`、`user_id`、`min_score`、`only_zero_hits`
  - 返回分页后的逐问题召回日志，包括召回 chunk、相似度、零召回标记、embedding 耗时和检索耗时
  - `retrieved_chunks` 保存融合排序后 Top3，包含 structure collection 排名、chunk collection 排名、融合分、命中的 query variant 和是否注入 LLM
- `GET /api/v1/admin/retrieval-stats`
  - 查询参数：`days`
  - 返回总查询数、零召回数量/比例、平均 Top1 分数、平均耗时和文档排行
- `GET /api/v1/admin/top-documents`
  - 查询参数：`limit`、`days`
  - 返回非零召回记录中的文档命中排行
- `GET /api/v1/admin/tokens`
  - 查询参数：`start_date`、`end_date`
  - 返回总输入/输出 Token、总调用次数和按用户聚合的 Token 消耗
- `GET /api/v1/admin/token-usage-logs`
  - 查询参数：`page`、`page_size`、`start_date`、`end_date`、`user_id`
  - 返回每次模型调用明细
- `GET /api/v1/admin/conversations`
  - 查询参数：`user_id`、`limit`、`offset`
  - 返回 MVP 阶段管理员可查看的所有员工对话
- `GET /api/v1/admin/conversations/{conversation_id}`
  - 返回对话元数据和原始消息
- `GET /api/v1/admin/system-prompt`
  - 返回当前 Prompt 文本、版本、更新人和更新时间
- `PUT /api/v1/admin/system-prompt`
  - 请求体：`{ "prompt_text": "..." }`
  - 更新 Prompt 版本，并清除 Redis Prompt 缓存

## 冒烟测试记录

使用已有真实模型问答数据验证：

- `GET /admin/retrieval-logs?page=1&page_size=5`：`200`
- `GET /admin/retrieval-stats?days=7`：`200`
  - `total_queries=2`
  - `zero_hit_count=1`
  - `zero_hit_rate=0.5`
  - `top_documents=[员工手册.md]`
- `GET /admin/top-documents?limit=5`：`200`
  - 仅统计非零召回文档
- `GET /admin/tokens`：`200`
  - `input_tokens=632`
  - `output_tokens=256`
  - `total_tokens=888`
  - `call_count=1`
- `GET /admin/token-usage-logs?page=1&page_size=5`：`200`
  - 最新日志：`provider=deepseek`，`model_name=deepseek-v4-flash`，`call_type=query_planning` 或 `call_type=chat_completion`
- `GET /admin/conversations?limit=5`：`200`
- `GET /admin/conversations/2`：`200`
- `GET /admin/system-prompt`：`200`

当前实现刻意保持 MVP 简洁：管理员可以查看原始对话文本，暂不做脱敏，也暂不引入细粒度审计角色。
