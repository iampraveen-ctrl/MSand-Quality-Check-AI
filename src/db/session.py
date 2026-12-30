"""Database engine initialization and safe SQLAlchemy session management."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from config.logging_config import get_logger
from config.settings import DATABASE_URL, ensure_runtime_directories
from src.db.models import Base

logger = get_logger(__name__)


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a SQLAlchemy engine with SQLite foreign-key enforcement and thread safety."""
    url = database_url or DATABASE_URL
    if url.startswith("sqlite:///"):
        ensure_runtime_directories()
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
        return engine
    return create_engine(url, pool_pre_ping=True, future=True)


def init_db(engine: Engine | None = None) -> Engine:
    """Create all database tables idempotently and return the engine."""
    target_engine = engine if engine is not None else create_db_engine()
    Base.metadata.create_all(bind=target_engine)
    logger.info("Database schema initialized successfully.")
    return target_engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to the given engine."""
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Provide a transactional scope around database operations with safe rollback."""
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("Database transaction failed; rolled back changes.")
        raise
    finally:
        session.close()
