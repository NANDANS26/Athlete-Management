"""
Athlete Management Platform - Database Engine & Session Management
SQLAlchemy 2.x connection pooling, session dependencies, and health checks.
"""

from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError
import logging
from backend.app.core.config import settings

logger = logging.getLogger("athlete_management.database")

# Configure database engine with connection pooling
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_recycle=settings.DB_POOL_RECYCLE,
    pool_pre_ping=True,  # Test connections before handing out from pool
    echo=False,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a transaction-safe database session.
    Automatically commits upon successful request completion and rolls back on exception.
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_db_health() -> dict:
    """
    Perform a quick live database connectivity query for readiness checks.
    """
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar()
            return {"connected": result == 1, "status": "healthy"}
    except SQLAlchemyError as e:
        logger.error(f"Database health check failed: {str(e)}")
        return {"connected": False, "status": "unhealthy", "error": str(e)}
