

from sqlalchemy.pool import NullPool
from unittest.mock import patch
from httpx import ASGITransport, AsyncClient
import pytest
import pytest_asyncio
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend
from sqlalchemy import text, create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import sessionmaker

from fastapi.testclient import TestClient
from app.main import app
from app.models.models import Base
from app.database import get_db, get_sync_db
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.limiter import limiter

from app.models.models import User
from app.dependencies.idempotency import get_current_user
from app.services.auth_service import get_current_user_optional


TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/ecommerce_test"

TEST_SYNC_DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5433/ecommerce_test"

FastAPICache.init(InMemoryBackend(), prefix="fastapi-cache")



@pytest_asyncio.fixture(scope="function")
async def db_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=NullPool,
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA public CASCADE;"))
        await conn.execute(text("CREATE SCHEMA public;"))
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA public CASCADE;"))
        await conn.execute(text("CREATE SCHEMA public;"))

    await engine.dispose()

@pytest_asyncio.fixture(scope="function")
async def db_session(db_engine):
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

@pytest.fixture(autouse=True)
def mock_email():
    with patch("resend.Emails.send"):
        yield

@pytest.fixture(autouse=True)
def setup_cache():
    FastAPICache.init(InMemoryBackend(), prefix="fastapi-cache")
    yield


@pytest_asyncio.fixture(scope="function")
async def client(db_engine):
    async_session_factory = async_sessionmaker(db_engine, expire_on_commit=False)

    
    sync_engine = create_engine(
        TEST_SYNC_DATABASE_URL,
        poolclass=NullPool,
        echo=False,
    )

    sync_session_factory = sessionmaker(
        bind=sync_engine,
        expire_on_commit=False
    )


    def _override_get_sync_db():
        with sync_session_factory() as session:
            yield session

    app.dependency_overrides[get_sync_db] = _override_get_sync_db



    async def _override_get_db():
        async with async_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db


    limiter.reset()

    try:
        with TestClient(app) as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()
        sync_engine.dispose()



@pytest_asyncio.fixture
async def buyer(db_session):
    user = User(
        email="buyer@test.com",
        hashed_password="hashed_password",
        roles=["buyer"],
    )

    db_session.add(user)
    
    await db_session.commit()

    await db_session.refresh(user)

    
    
    return user

@pytest_asyncio.fixture
async def seller(db_session):
    user = User(
        email="seller@test.com",
        hashed_password="hashed_password",
        roles=["seller"],
    )

    db_session.add(user)

    await db_session.commit()

    await db_session.refresh(user)

    return user


@pytest_asyncio.fixture
async def moderator(db_session):
    user = User(
        email="moderator@test.com",
        hashed_password="hashed_password",
        roles=["moderator"],
    )

    db_session.add(user)

    await db_session.commit()

    await db_session.refresh(user)

    return user


@pytest.fixture
def authenticate_as():
    def _authenticate(user):
            app.dependency_overrides[get_current_user] = lambda: user
            

            app.dependency_overrides[get_current_user_optional] = lambda: user
    return _authenticate

@pytest_asyncio.fixture
async def sync_db_session(db_engine):
    engine = create_engine(
        TEST_SYNC_DATABASE_URL,
        poolclass=NullPool,
        echo=False
    )
    SessionLocal = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    session = SessionLocal()

    try:
        yield session
    finally:
        session.close()
        engine.dispose()
