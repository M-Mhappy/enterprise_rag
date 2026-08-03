# Phase 6 Frontend

Phase 6 adds a Vite React frontend connected to the real FastAPI backend.

## Local URLs

- frontend: `http://127.0.0.1:5173`
- backend: `http://127.0.0.1:8000`
- Swagger: `http://127.0.0.1:8000/docs`

## Implemented Screens

- login
- employee chat
  - new conversation
  - conversation history
  - answer citations
  - retrieval metrics
- admin dashboard
  - overview metrics
  - document upload/delete
  - retrieval logs and retrieved chunks
  - token usage logs
  - all employee conversations
  - System Prompt view/update

## Commands

```powershell
cd frontend
npm install
npm run dev
npm run build
```

## Verification

- `npm run build`: passed
- `GET /health`: passed
- frontend dev server: `200`
- employee chat first question: passed
- employee chat second question in same conversation: passed

## Fix Notes

Milvus Lite must reuse a process-level `MilvusClient`. Creating a new client for each retrieval can trigger gRPC `Too many pings`, causing the second or later chat request to fail. The backend now keeps a singleton Milvus client and closes it during FastAPI shutdown.
