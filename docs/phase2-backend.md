# Phase 2 Backend

Phase 2 adds the FastAPI backend skeleton:

- Application entrypoint: `backend/app/main.py`
- API router: `backend/app/api/v1/router.py`
- Login endpoint: `POST /api/v1/auth/login`
- Current user endpoint: `GET /api/v1/auth/me`
- Async SQLAlchemy session setup
- User ORM model
- JWT creation and verification helpers

## Run The API

Make sure Phase 1 infrastructure is running:

```powershell
docker compose up -d
```

Start the backend:

```powershell
cd backend
& '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Smoke Test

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

Seeded accounts use password `123456`.
