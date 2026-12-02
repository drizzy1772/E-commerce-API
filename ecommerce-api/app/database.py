


from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import create_engine
from app.config import settings

base_url = settings.DATABASE_URL

async_url = base_url.replace("postgresql://", "postgresql+asyncpg://").replace("+psycopg2", "+asyncpg")
engine = create_async_engine(async_url, echo=False)
AsyncSessionLocal = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)
Base = declarative_base()

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


sync_url = settings.DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://").replace("+asyncpg", "+psycopg2")
sync_engine = create_engine(sync_url, pool_pre_ping=True)
SyncSession = sessionmaker(sync_engine, expire_on_commit=False)

def get_sync_db():
    with SyncSession() as session:
        yield session












