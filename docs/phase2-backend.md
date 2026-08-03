# 阶段二：后端基础

本阶段新增 FastAPI 后端骨架：

- 应用入口：`backend/app/main.py`
- API 路由：`backend/app/api/v1/router.py`
- 登录接口：`POST /api/v1/auth/login`
- 当前用户接口：`GET /api/v1/auth/me`
- 异步 SQLAlchemy 会话配置
- 用户 ORM 模型
- JWT 创建与校验工具

## 启动 API

先确认阶段一基础设施已经启动：

```powershell
docker compose up -d
```

启动后端：

```powershell
cd backend
& '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 冒烟测试

```powershell
$base = 'http://127.0.0.1:8000'
Invoke-RestMethod -Uri "$base/health"

$login = Invoke-RestMethod `
  -Method Post `
  -Uri "$base/api/v1/auth/login" `
  -ContentType 'application/json' `
  -Body (@{ email = 'admin@company.com'; password = '123456' } | ConvertTo-Json)

Invoke-RestMethod `
  -Uri "$base/api/v1/auth/me" `
  -Headers @{ Authorization = "Bearer $($login.access_token)" }
```

预置账号密码均为 `123456`。
