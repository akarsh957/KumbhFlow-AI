import time
import logging
from typing import AsyncGenerator, Dict, Any
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncAttrs,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

logger = logging.getLogger("kumbhflow.database")

# Create Async SQLAlchemy Engine with connection pooling
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_recycle=settings.DB_POOL_RECYCLE,
    connect_args={"timeout": 2.0} if "asyncpg" in settings.DATABASE_URL else {},
)

# Async Session Factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


class Base(AsyncAttrs, DeclarativeBase):
    """Base declarative class for all SQLAlchemy 2.0 ORM models."""
    pass


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency yielding an async database session per request.
    Rolls back automatically on exception and guarantees closure.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_database_health() -> Dict[str, Any]:
    """
    Validates database connectivity and verifies that the PostGIS spatial extension
    is installed and fully operational.
    
    Returns:
        dict: Health status containing connection state, PostgreSQL version,
              PostGIS extension version, and roundtrip query latency in ms.
    """
    start_time = time.perf_counter()
    health_report: Dict[str, Any] = {
        "status": "unhealthy",
        "database_connected": False,
        "postgis_enabled": False,
        "postgres_version": None,
        "postgis_version": None,
        "latency_ms": None,
        "error": None,
    }

    try:
        async with engine.connect() as conn:
            # Query standard PostgreSQL version
            pg_res = await conn.execute(text("SELECT version();"))
            pg_row = pg_res.fetchone()
            health_report["postgres_version"] = pg_row[0] if pg_row else "Unknown"

            # Query PostGIS version
            try:
                gis_res = await conn.execute(text("SELECT PostGIS_Version();"))
                gis_row = gis_res.fetchone()
                if gis_row and gis_row[0]:
                    health_report["postgis_version"] = gis_row[0]
                    health_report["postgis_enabled"] = True
            except Exception as gis_err:
                health_report["postgis_enabled"] = False
                health_report["error"] = f"PostGIS query failed: {str(gis_err)}"
                logger.warning(f"PostGIS check failed: {gis_err}")

            latency = (time.perf_counter() - start_time) * 1000.0
            health_report["latency_ms"] = round(latency, 2)
            health_report["database_connected"] = True

            if health_report["postgis_enabled"]:
                health_report["status"] = "healthy"
            else:
                health_report["status"] = "degraded (missing postgis)"

    except Exception as exc:
        health_report["status"] = "unhealthy"
        health_report["error"] = str(exc)
        logger.warning(f"Database connection offline: {exc}. Operating in in-memory simulation mode.")

    return health_report
