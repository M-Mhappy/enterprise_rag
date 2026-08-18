from pathlib import Path

import asyncpg

from app.core.admin_ops_ddl import ADMIN_OPS_DDL
from app.core.config import settings

INIT_SQL = Path(__file__).resolve().parents[2].parent / "init.sql"


async def apply_schema() -> None:
    """幂等建表：直接执行 init.sql 全文 + 新模块 DDL。

    - 用 asyncpg 原生连接执行（simple query 协议支持多语句/DO 块/$$ 函数体）。
    - 全部为 CREATE TABLE IF NOT EXISTS / CREATE EXTENSION IF NOT EXISTS 等幂等语句。
    - 不执行 seed.sql，避免污染 Docker 开发库中的种子数据。
    """
    url = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(url)
    try:
        sql = INIT_SQL.read_text(encoding="utf-8")
        await conn.execute(sql)
        await conn.execute(ADMIN_OPS_DDL)
    finally:
        await conn.close()
