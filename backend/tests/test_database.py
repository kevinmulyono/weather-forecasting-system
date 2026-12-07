"""Database configuration and session lifecycle tests, without remote access."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlmodel import create_engine

from app import main


@pytest.fixture
def database_module():
    from app import database

    get_engine = database.get_engine
    get_engine.cache_clear()
    yield database
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_engine.cache_clear()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_postgres_url_uses_psycopg_and_reuses_engine(database_module, monkeypatch, scheme):
    monkeypatch.setenv(
        "DATABASE_URL", f"{scheme}://app:p%40ss@localhost:5432/weather?sslmode=verify-full"
    )
    engine = database_module.get_engine()

    assert engine is database_module.get_engine()
    assert engine.url.drivername == "postgresql+psycopg"
    assert engine.url.password == "p@ss"
    assert engine.url.query["sslmode"] == "verify-full"


def test_postgres_connection_defaults_to_tls(database_module, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://app:secret@localhost/weather")

    assert database_module.get_engine().url.query["sslmode"] == "require"


def test_missing_database_url_fails_clearly(database_module, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValueError, match="DATABASE_URL"):
        database_module.get_engine()


@pytest.mark.parametrize(
    "url",
    ["not-a-url-with-secret", "sqlite:///secret.db", "postgresql://app:secret@localhost:bad/db"],
)
def test_invalid_database_url_does_not_expose_credentials(database_module, monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)

    with pytest.raises(ValueError) as error:
        database_module.get_engine()

    assert "DATABASE_URL" in str(error.value)
    assert "secret" not in str(error.value)


@pytest.mark.parametrize("fail", [False, True])
def test_session_releases_connection_and_rolls_back_uncommitted_work(
    database_module, monkeypatch, tmp_path, fail
):
    engine = create_engine(f"sqlite:///{tmp_path / 'sessions.db'}")
    monkeypatch.setattr(database_module, "get_engine", lambda: engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE entries (value INTEGER)"))

    dependency = database_module.get_session()
    session = next(dependency)
    session.execute(text("INSERT INTO entries VALUES (1)"))
    assert engine.pool.checkedout() == 1
    if fail:
        with pytest.raises(ValueError, match="operation failed"):
            dependency.throw(ValueError("operation failed"))
    else:
        dependency.close()

    assert engine.pool.checkedout() == 0
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM entries")) == 0
    engine.dispose()


def test_session_allows_caller_to_commit(database_module, monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'commit.db'}")
    monkeypatch.setattr(database_module, "get_engine", lambda: engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE entries (value INTEGER)"))

    dependency = database_module.get_session()
    session = next(dependency)
    session.execute(text("INSERT INTO entries VALUES (1)"))
    session.commit()
    dependency.close()

    with engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM entries")) == 1
    engine.dispose()


@pytest.mark.parametrize(
    "error",
    [
        OperationalError("SELECT 1", {}, Exception("private-password")),
        ValueError("private-password"),
    ],
)
def test_health_returns_503_without_leaking_database_error(monkeypatch, error):
    def unavailable_engine():
        raise error

    monkeypatch.setattr(main, "get_engine", unavailable_engine, raising=False)
    response = TestClient(main.app).get("/health")
    assert response.status_code == 503
    assert response.json()["database"] == "disconnected"
    assert "private-password" not in response.text


def test_health_returns_503_when_model_is_not_loaded(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'health.db'}")
    monkeypatch.setattr(main, "get_engine", lambda: engine)
    monkeypatch.setattr(main, "is_model_loaded", lambda: False)

    response = TestClient(main.app).get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "error",
        "database": "connected",
        "model_loaded": False,
    }
    engine.dispose()
