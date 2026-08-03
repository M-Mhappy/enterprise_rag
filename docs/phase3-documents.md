# 阶段三：文档处理

本阶段为管理员新增文档入库能力：

- `POST /api/v1/admin/documents`
- `GET /api/v1/admin/documents`
- `DELETE /api/v1/admin/documents/{doc_id}`

文档入库流程：

1. 校验文件类型，仅支持 `.md` 或 `.docx`。
2. 将文件保存到 `backend/uploads/{year}/{month}/`。
3. 解析纯文本，并保留标题路径作为 `section_path`。
4. 按 `CHUNK_SIZE` 和 `CHUNK_OVERLAP` 切分文本。
5. 生成 embedding。
6. 将分块写入 Milvus Lite。
7. 将文档元数据保存到 PostgreSQL 的 `documents` 表。

## Embedding

后端固定使用 SiliconFlow embedding 接口，默认模型为 `BAAI/bge-m3`。

`SILICONFLOW_API_KEY` 是必填项。如果未配置，文档上传和员工问答都会在 embedding 阶段报错。

如果历史环境中曾用非 SiliconFlow embedding 上传过文档，需要删除旧文档并重新上传，确保文档向量和查询向量都来自 SiliconFlow。

## 冒烟测试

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

## Milvus Lite 注意事项

Milvus Lite 使用本地文件锁。同一时间只应由一个进程打开 `backend/milvus_data/enterprise_copilot.db`。

如果 API 服务正在运行，不要再用另一个 Python 进程直接检查同一个 Milvus Lite 数据库文件。
