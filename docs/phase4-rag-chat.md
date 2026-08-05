# 阶段四：RAG 问答

本阶段新增员工问答流程：

- `POST /api/v1/chat`
- `GET /api/v1/chat/history`
- `GET /api/v1/chat/history/{conversation_id}`

LangGraph 流程如下：

```text
prepare -> retrieve -> check
  -> respond_directly -> log_metrics -> END
  -> generate -> log_metrics -> END
  -> no_knowledge -> log_metrics -> END
```

检索配置：

- `STRUCTURE_TOP_K=5`
- `DENSE_TOP_K=5`
- `TOP_K=3`
- `FINAL_SCORE_THRESHOLD=0.5`
- `STRUCTURE_SCORE_WEIGHT=0.4`
- `DENSE_SCORE_WEIGHT=0.6`
- 正文 chunk 集合：`enterprise_copilot_chunks`
- 结构索引集合：`enterprise_copilot_structure_chunks`
- 本地 Milvus Lite 文件路径由 `MILVUS_LITE_URI` 配置

查询规划与混合检索：

- DeepSeek 先基于 `文档名 + 一级章节目录` 判断是否需要知识库。
- 不需要知识库时，直接返回查询规划结果，不调用 embedding，不查询 Milvus。
- 需要知识库时，DeepSeek 生成 2 条 query variants，不再提取关键词。
- 上传文档时会对 `chunk_text` 和 `structure_text` 分别 embedding，并写入两个 Milvus collection。
- `structure_text` 由 `文件名 + 章节标题 + chunk 内所有 ### 子标题` 组成。
- 2 条 query variants 分别检索 structure collection Top5，且只保留分数大于 `0.5` 的结构化候选。
- 2 条 query variants 分别检索 chunk collection Top5，同一 chunk 取最高 dense 分。
- 结构化召回和 dense 召回合并去重后，按 `structure_score * 0.4 + dense_score * 0.6` 计算融合分。
- 融合排序取 Top3 写入召回日志。
- Top3 中 `final_score > 0.5` 的 chunk 注入 LLM 上下文。
- 如果需要知识库但 Top3 全部不大于融合分阈值，直接返回“知识库无相关内容，请咨询有关人员。”。

生成阶段在配置 `DEEPSEEK_API_KEY` 后使用 DeepSeek。

## 环境变量

后端会读取两个位置的环境变量文件：

- 项目根目录 `.env`
- `backend/.env`

真实检索与生成需要配置：

```env
DEEPSEEK_API_KEY=...
SILICONFLOW_API_KEY=...
DEEPSEEK_MODEL=deepseek-v4-flash
EMBEDDING_MODEL=BAAI/bge-m3
MILVUS_LITE_URI=./milvus_data/enterprise_copilot.db
MILVUS_STRUCTURE_COLLECTION=enterprise_copilot_structure_chunks
```

当前版本固定使用 SiliconFlow embedding。`SILICONFLOW_API_KEY` 为空时，文档上传和查询 embedding 都会失败，不再使用本地 embedding。

请使用 `MILVUS_LITE_URI`，不要使用 `MILVUS_URI`。`MILVUS_URI` 可能被 `pymilvus` 在导入阶段解释为远程服务器 URI，从而导致 `./milvus_data/enterprise_copilot.db` 这类本地 Lite 路径报错。

## 冒烟测试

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

如果当前 active 文档来自历史非 SiliconFlow embedding，需要删除旧文档并重新上传，确保文档向量和查询向量都来自 SiliconFlow。

## 真实模型验证记录

在 ignored 的 `backend/.env` 中配置 `DEEPSEEK_API_KEY` 和 `SILICONFLOW_API_KEY` 后：

- 已上传 `data/hr/员工手册.md`
- `embedding_provider`：`siliconflow`
- 上传分块数：`23`
- 员工问题：`年假几天？`
- 检索结果：`hit_count=3`，`candidate_count` 为结构化召回和 dense 召回去重后的候选数，`top1_score` 为融合 Top1 分数，`score_threshold=0.5`
- Token 日志：`provider=deepseek`，`model_name=deepseek-v4-flash`，`call_type=query_planning` 和 `call_type=chat_completion`

聊天和上传接口会将上游 embedding 或 LLM 请求失败映射为 `502 Bad Gateway`。
