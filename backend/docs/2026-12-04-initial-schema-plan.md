# Initial Database Schema Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prepare SQLModel ORM tables and a final initial Alembic migration without updating Supabase.

**Architecture:** Separate persistent ORM models from API response schemas. Use Alembic with registered SQLModel metadata and offline PostgreSQL SQL generation; never create tables at application startup.

**Tech Stack:** SQLModel, SQLAlchemy, Alembic, Psycopg 3, pytest.

**Spec:** [Approved design](2026-12-04-initial-schema-design.md).

## Global Constraints

- All changes stay in `backend`.
- Do not connect to or modify Supabase during this work.
- Do not run online migrations, seed rows, or change existing API contracts.
- No commit or push is authorized by this schema task.

## Review Focus

1. Wrong city references must fail instead of creating orphan history.
2. Refresh identities must reject duplicates without merging different horizons or versions.
3. Local forecast dates must not be inferred from UTC timestamp dates.
4. Tables must not become publicly writable through Supabase Data API.
5. Offline migration checks must work with no database credentials or network.

## Task 1: SQLModel tables

**Files:**
- Create `backend/app/models/__init__.py`, `city.py`, `weather.py`, `prediction.py`.
- Create `backend/tests/test_models.py`.

**Interfaces:**
- Produces `City`, `WeatherDaily`, `Prediction`, registered in `SQLModel.metadata`.
- Relationships: `City.weather_history`, `City.predictions`, and each child's `city`.
- Fields, uniqueness, bounds, and deletion behavior follow the approved design.

- [x] Write tests for ORM round trips, timestamp defaults, relationships,
  duplicate city/weather/prediction identities, foreign keys and restricted
  deletion, bounds, four condition values, distinct horizons/model versions.
- [x] Verify the tests fail before implementing the models.
- [x] Implement the three tables with named database constraints and relationships.
  Use a PostgreSQL-only date arithmetic check; test its compilation separately
  rather than pretending SQLite implements PostgreSQL date subtraction.
- [x] Verify the model tests pass with isolated local SQLite databases.

## Task 2: Initial migration and documentation

**Files:**
- Modify `backend/requirements.txt` to declare Alembic.
- Create `backend/alembic.ini`, `backend/alembic/env.py`,
  `backend/alembic/script.py.mako`.
- Create `backend/alembic/versions/0001_initial_schema.py`.
- Create `backend/tests/test_migrations.py`.
- Update `backend/README.md`.

**Interfaces:**
- Consumes the registered models from Task 1.
- Produces revision `0001_initial_schema`, with `down_revision=None`,
  `upgrade() -> None`, and `downgrade() -> None`.
- Offline mode uses PostgreSQL dialect, without resolving `DATABASE_URL`.
- Future online mode uses existing `app.database.get_engine()` only when
  explicitly invoked; it is never executed as part of this task.

- [x] Write failing tests asserting a single revision head, offline upgrade and
  downgrade SQL, exactly three application tables, ORM/migration column,
  type/default/constraint/index parity, date-horizon enforcement, and table
  security statements for all three tables.
- [x] In offline tests, make any attempted network connection fail immediately.
- [x] Install Alembic in `backend/.venv` and add the migration environment.
- [x] Write explicit versioned table/index/constraint operations matching ORM
  metadata, enable RLS, and revoke access from `anon` and `authenticated`.
  Downgrade drops children before cities; document that execution destroys data.
- [x] Generate the PostgreSQL offline SQL artifact at
  `backend/alembic/initial_schema.sql`, review it for secrets and metadata drift,
  and verify tests pass. Do not execute the SQL.
- [x] Document offline preview commands, schema decisions, no seeds, and the
  PostgreSQL execution/security verification still needed before deployment.

## Final verification

- [x] Run from `backend`:
  `$env:PYTHONPATH = (Resolve-Path '..').Path`;
  `$env:PYTHONDONTWRITEBYTECODE = '1'`;
  `.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider`.
- [x] Run `.\.venv\Scripts\python.exe -m pip check` and `git diff --check`.
- [x] Confirm only `backend` files changed and no `.env` is tracked.
- [x] Report test results and explicitly state no online migration was run.

## Execution

Native implementation approved by the user and executed in this session. The
two tasks share ORM metadata, and the deliverable is an offline revision, not a
database deployment. Preserve all existing connection-module changes; do not
commit them incidentally.
