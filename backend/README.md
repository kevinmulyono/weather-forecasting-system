# Backend database connection

The backend uses SQLModel with the Psycopg 3 PostgreSQL driver.

## Local setup

Run from `backend` using its virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` only if `.env` does not already exist.
Set `DATABASE_URL` using the connection string from Supabase's **Connect** menu.
URL-encode special characters in the database password.

- Direct connections normally require IPv6.
- The shared session pooler on port 5432 supports IPv4.
- This setup targets direct or session-mode connections. Transaction-mode poolers
  require separate review of driver/prepared-statement settings.
- Do not commit `.env` or include connection strings in logs.
- At deployment, configure `DATABASE_URL` through the hosting environment.

`app/database.py` loads `backend/.env` independently of the current working
directory, without overriding existing environment variables. It accepts
`postgres://`, `postgresql://`, and `postgresql+psycopg://`, normalizes the driver
to Psycopg, and defaults to `sslmode=require` if no SSL mode is specified.
For server certificate verification, configure `verify-full` and the appropriate
Supabase CA certificate.

## Engine and sessions

`get_engine()` creates a cached engine without immediately opening a connection.
The pool allows up to five connections per application process, with no overflow.
The application initializes the engine at startup and disposes its pool on shutdown.
A missing or invalid `DATABASE_URL` prevents startup.

Use `get_session()` as a FastAPI dependency for database operations.
Callers must explicitly call `session.commit()` for writes; closing a session
rolls back uncommitted work and releases its connection.

`GET /health` runs only `SELECT 1` and reports database connectivity and model
readiness. It returns HTTP 503 when either dependency is unavailable.
Database errors and credentials are not included in its response.

No tables are created automatically. Models and a prepared initial migration are
described below. Seeds, weather ingestion, and prediction persistence remain
separate work.

## ORM schema and initial migration

The SQLModel models are exported by `app.models`:

| Model / table | Purpose | Unique identity |
| --- | --- | --- |
| `City` / `cities` | City coordinates and IANA timezone | `name` |
| `WeatherDaily` / `weather_daily` | Complete daily Open-Meteo values | `city_id, date` |
| `Prediction` / `predictions` | Versioned forecasts for horizons 1–3 | `city_id, origin_date, horizon, model_name, model_version` |

The database tables are separate from the Pydantic response schemas. Weather
columns keep the original names from `docs/model_io.md`; timestamps use
`TIMESTAMP WITH TIME ZONE`, while weather/origin/target dates remain local
calendar dates. Runtime connections must resolve unqualified table names to the
`public` schema, as on the default Supabase setup.

Foreign keys prohibit deleting cities with history. Database checks constrain
coordinates, humidity, probabilities, rain, wind, pressure, temperature ranges,
forecast horizons, and the four weather conditions. PostgreSQL additionally
enforces `target_date = origin_date + horizon`.

Use `Prediction.model_validate(payload)` to validate date consistency before
inserting: constructing SQLModel table objects directly does not run every
Pydantic validator. PostgreSQL constraints remain the final enforcement layer.
Incomplete weather records must be handled before persistence, not saved as
partially populated rows.

Revision `alembic/versions/0001_initial_schema.py` creates three tables, their
constraints, and a city/target/horizon prediction index. It also enables RLS and
revokes table and sequence access from `PUBLIC`, `anon`, and `authenticated`.
The Alembic version table also has RLS enabled and public-role access revoked,
so the migration history cannot be changed through the public Data API.
There are no public policies and no seed rows. Future runtime roles must have
deliberately scoped grants and policies; enabling RLS does not restrict table
owners or roles with `BYPASSRLS`.

### Safe offline preview

From `backend`, these commands inspect files or emit SQL only:

```powershell
.\.venv\Scripts\python.exe -m alembic heads
.\.venv\Scripts\python.exe -m alembic upgrade head --sql
.\.venv\Scripts\python.exe -m alembic downgrade head:base --sql
```

**Keep `--sql` on preview commands. Removing it runs migrations against
`DATABASE_URL` and requires explicit deployment approval.**

The upgrade SQL is also provided in `alembic/initial_schema.sql` for review,
with trailing whitespace removed. Do not execute it until database deployment
is explicitly approved. Its `INSERT` updates Alembic's version record, not city
or weather seed data. Use either Alembic's migration runner or the reviewed
script for deployment, not both.

The prepared downgrade deletes the application tables and their data. Do not
run it as a routine verification command.

For future deployments, inspect existing-object conflicts, actual roles/grants,
and runtime-role access for that target. Exercise constraint rejection and
backup/rollback procedures on an approved disposable PostgreSQL environment;
offline compilation alone does not prove live behavior.

### Supabase deployment status

On 4 December 2026, the user authorized and the backend applied revision
`0001_initial_schema` to the Supabase database configured in `DATABASE_URL`.
Read-only verification confirmed ORM/schema parity, constraints, RLS, public-role
access restrictions, and a healthy backend. All three application tables are
empty; no seed or weather/prediction data was inserted.

See [the migration report](docs/2026-12-04-supabase-migration.md) for the checks
performed and the remaining integration work.

## Tests

```powershell
$env:PYTHONPATH = (Resolve-Path '..').Path
$env:PYTHONDONTWRITEBYTECODE = '1'
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider
```

Database tests use local SQLite databases or controlled connection failures.
They do not connect to Supabase or modify its schema.
Migration tests prohibit database connections and compile PostgreSQL SQL offline.
SQLite cannot verify PostgreSQL date arithmetic, timestamp timezone storage, or
RLS: offline checks cover the emitted definitions, not their live enforcement.
