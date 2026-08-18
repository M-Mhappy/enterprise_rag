import asyncio
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import get_current_user, get_session, require_admin
from app.core.config import settings
from app.main import app
from app.models.user import User, UserRole
from tests.fixtures.db import apply_schema

# 测试直接运行在 Docker 里的现有 Postgres；隔离靠"每测试一个事务、结束回滚"
TEST_DB_URL = settings.database_url


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    await apply_schema()
    engine = create_async_engine(TEST_DB_URL, echo=False, pool_pre_ping=True)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    connection = await test_engine.connect()
    transaction = await connection.begin()
    session_maker = async_sessionmaker(bind=connection, expire_on_commit=False, autoflush=False)
    session = session_maker()

    async def _get_test_session() -> AsyncSession:
        yield session

    app.dependency_overrides[get_session] = _get_test_session
    yield session
    await session.close()
    app.dependency_overrides.clear()
    await transaction.rollback()
    await connection.close()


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
    """在当前事务里插入真实用户行（用于外键约束）。"""
    await db_session.execute(text(
        "INSERT INTO users (id, email, password_hash, role, full_name) "
        "VALUES (1001, 'zhangsan@company.com', 'x', 'employee', '张三') "
        "ON CONFLICT (id) DO NOTHING"
    ))
    await db_session.execute(text(
        "INSERT INTO users (id, email, password_hash, role, full_name) "
        "VALUES (1, 'admin@company.com', 'x', 'admin', '系统管理员') "
        "ON CONFLICT (id) DO NOTHING"
    ))
    await db_session.flush()
