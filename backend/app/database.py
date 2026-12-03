"""Shared PostgreSQL engine and request-scoped SQLModel sessions."""

import os
from collections.abc import Generator
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlmodel import Session, create_engine

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Create one lazy engine per process; no database schema changes."""
    raw_url = os.getenv("DATABASE_URL", "").strip()
    if not raw_url:
        raise ValueError("DATABASE_URL must be configured.")
    try:
        url = make_url(raw_url)
        if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
            raise ValueError
        if not url.host or not url.database:
            raise ValueError
    except (ArgumentError, ValueError):
        raise ValueError("DATABASE_URL must be a valid PostgreSQL connection URL.") from None

    url = url.set(
        drivername="postgresql+psycopg",
        query={"sslmode": "require", **url.query},
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=0,
        pool_timeout=10,
        connect_args={"connect_timeout": 10},
        hide_parameters=True,
    )


def get_session() -> Generator[Session, None, None]:
    """Callers commit explicitly; closing rolls back uncommitted work."""
    with Session(get_engine()) as session:
        yield session
