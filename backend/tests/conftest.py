import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool, StaticPool

from app.core.config import settings
from app.db.base import Base
from app.db.seed import seed_demo_data
from app.db.session import get_db
from app.main import app


def _assert_safe_test_url(test_url: str, dev_url: str) -> None:
    """Hard safety guard: destructive tests must never target the development database."""
    if test_url.startswith("sqlite"):
        return
    if test_url == dev_url:
        raise RuntimeError("REFUSING TO RUN TESTS: TEST_DATABASE_URL equals DATABASE_URL.")
    db_name = (make_url(test_url).database or "").lower()
    if "test" not in db_name:
        raise RuntimeError(f"REFUSING TO RUN TESTS: test database name '{db_name}' does not contain 'test'.")


@pytest_asyncio.fixture()
async def test_session_factory():
    test_url = settings.test_database_url
    _assert_safe_test_url(test_url, settings.database_url)

    if test_url.startswith("sqlite"):
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    else:
        # Isolated PostgreSQL test database (NullPool avoids event-loop reuse issues across tests)
        engine = create_async_engine(test_url, poolclass=NullPool)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as db:
        await seed_demo_data(db)

    yield factory

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture()
async def client(test_session_factory):
    # Prevent lifespan from touching dev DB during tests
    old_seed = settings.seed_demo_data
    settings.seed_demo_data = False

    async def override_get_db():
        async with test_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
    settings.seed_demo_data = old_seed
