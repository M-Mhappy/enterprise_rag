# 阶段六：前端

本阶段新增 Vite React 前端，并对接真实 FastAPI 后端。

## 本地地址

- 前端：`http://127.0.0.1:5173`
- 后端：`http://127.0.0.1:8000`
- Swagger：`http://127.0.0.1:8000/docs`

## 已实现页面

- 登录
- 员工问答
  - 新建对话
  - 对话历史
  - 仅展示回答内容，不展示召回来源和检索指标
- 管理员看板
  - 总览指标
  - 文档上传/删除
  - 召回日志、rerank Top4、dense/BM25 原始排名和注入状态
  - Token 调用明细
  - 所有员工对话
  - System Prompt 查看/更新

## 命令

```powershell
cd frontend
npm install
npm run dev
npm run build
```

## 验证记录

- `npm run build`：通过
- `GET /health`：通过
- 前端开发服务：`200`
- 员工首次提问：通过
- 员工在同一对话中连续第二问：通过

## 修复记录

Milvus Lite 必须复用进程级 `MilvusClient`。如果每次检索都创建新客户端，可能触发 gRPC `Too many pings`，导致第二次或后续聊天请求失败。

当前后端已改为保持单例 Milvus 客户端，并在 FastAPI 关闭时释放连接。
