"""Compile and inspect PostgreSQL migrations without opening any connections."""

from io import StringIO
from pathlib import Path
import re
import socket

import pytest
import psycopg
from sqlalchemy.dialects import postgresql
from sqlalchemy.engine import Engine
from sqlalchemy.schema import CreateIndex, CreateTable, MetaData
from sqlmodel import SQLModel

BACKEND = Path(__file__).resolve().parents[1]
ARTIFACT = BACKEND / "alembic" / "initial_schema.sql"


@pytest.fixture(autouse=True)
def forbid_network_and_database(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("Offline migration attempted a database or network connection")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(psycopg, "connect", forbidden)
    monkeypatch.setattr(Engine, "connect", forbidden)


def migration_config():
    from alembic.config import Config

    output = StringIO()
    config = Config(str(BACKEND / "alembic.ini"), output_buffer=output)
    return config, output


def render_sql(direction="upgrade"):
    from alembic import command

    config, output = migration_config()
    if direction == "upgrade":
        command.upgrade(config, "head", sql=True)
    else:
        command.downgrade(config, "head:base", sql=True)
    return output.getvalue()


def table_definitions(sql):
    """Compare semantic DDL lines independent of constraint iteration order."""
    return {
        name: {
            " ".join(line.strip().rstrip(",").split())
            for line in definition.splitlines() if line.strip()
        }
        for name, definition in re.findall(
            r"CREATE TABLE public\.(\w+) \((.*?)\n\);", sql, re.DOTALL
        )
    }


def test_revision_has_one_initial_head():
    from alembic.script import ScriptDirectory

    config, _ = migration_config()
    script = ScriptDirectory.from_config(config)
    assert script.get_heads() == ["0001_initial_schema"]
    assert script.get_revision("0001_initial_schema").down_revision is None


def test_offline_upgrade_works_without_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    sql = render_sql()

    assert set(table_definitions(sql)) == {
        "cities", "weather_daily", "predictions", "alembic_version"
    }
    assert "target_date = origin_date + horizon" in sql
    assert "TIMESTAMP WITH TIME ZONE" in sql


def test_migration_matches_orm_tables_and_indexes():
    from app.models import City, Prediction, WeatherDaily  # register metadata

    sql = render_sql()
    metadata = MetaData()
    for table in SQLModel.metadata.sorted_tables:
        table.to_metadata(metadata, schema="public")
    expected_sql = "\n".join(
        f"{CreateTable(table).compile(dialect=postgresql.dialect())};"
        for table in metadata.sorted_tables
    )
    actual = table_definitions(sql)
    for name, definition in table_definitions(expected_sql).items():
        assert actual[name] == definition, f"ORM/migration drift in {name}"
    for table in metadata.tables.values():
        for index in table.indexes:
            expected_index = str(CreateIndex(index).compile(dialect=postgresql.dialect()))
            assert " ".join(expected_index.split()) in " ".join(sql.split())


@pytest.mark.parametrize("table", ["cities", "weather_daily", "predictions"])
def test_initial_tables_are_not_exposed_to_public_api_roles(table):
    sql = render_sql()

    assert f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY;" in sql
    assert f"REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated;" in sql
    assert (
        f"REVOKE ALL ON SEQUENCE public.{table}_id_seq FROM PUBLIC, anon, authenticated;"
        in sql
    )
    assert "CREATE POLICY" not in sql
    assert not re.search(r"^\s*GRANT\s", sql, re.MULTILINE)


def test_migration_version_record_is_not_exposed_to_public_api_roles():
    sql = render_sql()

    assert "ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;" in sql
    assert (
        "REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC, anon, authenticated;"
        in sql
    )
    assert sql.index("REVOKE ALL ON TABLE public.alembic_version") < sql.index(
        "INSERT INTO public.alembic_version"
    )


def test_offline_downgrade_drops_children_before_cities():
    sql = render_sql("downgrade")

    assert sql.index("DROP TABLE public.predictions;") < sql.index("DROP TABLE public.cities;")
    assert sql.index("DROP TABLE public.weather_daily;") < sql.index("DROP TABLE public.cities;")
    assert "DROP INDEX public.ix_predictions_city_target_horizon;" in sql


def test_sql_does_not_embed_database_credentials(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://private-user:private-password@never-connect/db"
    )
    sql = render_sql()

    for secret in ["private-user", "private-password", "never-connect", "postgresql://"]:
        assert secret not in sql


def test_checked_in_sql_matches_revision():
    artifact = "\n".join(line.rstrip() for line in ARTIFACT.read_text(encoding="utf-8").splitlines())
    generated = "\n".join(line.rstrip() for line in render_sql().splitlines())
    assert artifact.strip() == generated.strip()
