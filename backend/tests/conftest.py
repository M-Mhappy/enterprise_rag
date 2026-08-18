import asyncio
import sys
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.api.deps import get_current_user, get_session, require_admin
from app.core.config import settings
from app.main import app
from app.models.user import User, UserRole
from tests.fixtures.db import apply_schema

# 测试直接运行在 Docker 里的现有 Postgres；隔离靠"每测试独立 engine/session，
# 未提交事务随连接关闭自动回滚"。所有 fixture 与测试统一 function 级
# event loop，避免 asyncpg 连接跨 loop 复用。
TEST_DB_URL = settings.database_url


class NoCommitSession(AsyncSession):
    """测试用 Session：把 commit 降级为 flush。

    业务端点会调用 session.commit()；测试隔离依赖"不提交、连接关闭时
    自动回滚"，故拦截 commit，数据只留在当前事务内，绝不落库。
    """

    async def commit(self) -> None:
        await self.flush()


@pytest.fixture(scope="session")
def event_loop_policy():
    """Windows 上强制 SelectorEventLoop（asyncpg 在 ProactorEventLoop 下
    可能出现 'unknown protocol state' 类协议错乱）。"""
    if sys.platform == "win32":
        return asyncio.WindowsSelectorEventLoopPolicy()
    return asyncio.DefaultEventLoopPolicy()


@pytest_asyncio.fixture
async def db_schema():
    """函数级：幂等建表（独立 asyncpg 连接，用完即关，不跨 loop）。"""
    await apply_schema()


@pytest_asyncio.fixture
async def db_session(db_schema) -> AsyncSession:
    """每测试独立 engine + session；未提交事务随 close/dispose 自动回滚。

    seed_employee 等 fixture 只 add 不 flush，DB 操作统一在 test body 的
    greenlet 上下文执行，避免 asyncpg 协议状态机错乱。
    """
    engine = create_async_engine(TEST_DB_URL, echo=False, pool_pre_ping=True)
    session = NoCommitSession(bind=engine, expire_on_commit=False, autoflush=False)

    async def _get_test_session() -> AsyncSession:
        yield session

    app.dependency_overrides[get_session] = _get_test_session
    try:
        yield session
    finally:
        app.dependency_overrides.clear()
        await session.close()
        await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def _fake_user(role: UserRole, user_id: int, full_name: str, email: str) -> User:
    return User(
        id=user_id, email=email, password_hash="x", role=role,
        full_name=full_name, is_active=True,
    )


@pytest_asyncio.fixture
async def employee_client(db_session):
    user = _fake_user(UserRole.EMPLOYEE, 1001, "张三", "zhangsan@company.com")

    async def _override():
        yield user

    app.dependency_overrides[get_current_user] = _override
    yield user
    app.dependency_overrides.pop(get_current_user, None)


@pytest_asyncio.fixture
async def admin_client(db_session):
    user = _fake_user(UserRole.ADMIN, 1, "系统管理员", "admin@company.com")

    async def _override():
        yield user

    app.dependency_overrides[get_current_user] = _override
    app.dependency_overrides[require_admin] = _override
    yield user
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(require_admin, None)


@pytest_asyncio.fixture
async def seed_employee(db_session: AsyncSession):
    """在当前事务里加入测试员工行（外键约束用）。

    add 后立即 flush：users(1001) 先落库（事务内），避免后续 INSERT
    依赖 users 的行时因 UOW 排序不确定触发外键失败（裸 FK 列无 relationship
    时不参与 UOW 依赖排序）。固定 id=1001 + 独立邮箱避免撞 seed.sql 唯一约束。
    """
    db_session.add(User(
        id=1001, email="test_employee@company.com", password_hash="x",
        role=UserRole.EMPLOYEE, full_name="张三",
    ))
    await db_session.flush()
