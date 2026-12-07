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

## Read-only city and weather API

Both routes query the configured database through SQLModel. They do not seed
records, fetch Open-Meteo, compute predictions, or change stored data.

| Endpoint | Response |
| --- | --- |
| `GET /cities` | `{"cities":[{"city":"...","latitude":0,"longitude":0,"timezone":"..."}]}`; values shown here are structural placeholders |
| `GET /weather/{city}` | `location`, `today`, and `recent_history`, matching the frontend contract |

Cities are returned in primary-key order using stored metadata, not a hardcoded
fallback. With no city rows, `/cities` returns HTTP 200 and `{"cities":[]}`.
The weather endpoint trims the supplied name and ignores capitalization. A city
not present in the database returns HTTP 404; a stored city without a row for
today in its own timezone uses the latest summary from the preceding 14 days,
retaining its observation date. Missing recent data returns HTTP 503. An invalid stored timezone or database/configuration failure returns a
generic HTTP 503 without SQL or connection details.

The `today` object maps stored mean/max/min temperatures, precipitation,
humidity, maximum daily wind speed and surface pressure to the locked API field
names. Dates remain local to the city; units remain °C, mm, %, km/h and hPa.

`recent_history` includes dates with weather or predictions in the preceding
14 local calendar days, sorted ascending. Only horizon t+1 is used for comparison.
If multiple model names/versions exist for a target date, the latest
`generated_at` wins, followed by highest record ID on ties. This is a display
selection policy, not proof that predictions were issued before their target
date or an unbiased evaluation metric. Missing actual/predicted values are
`null`, never zero; no history gives `[]`.

The two routes are documented automatically in Swagger at `/docs`. Seed the
five cities before expecting a populated dashboard. Daily weather can be
populated by the authenticated `/internal/update` flow described below.

## Open-Meteo daily provider

`app.services.open_meteo.fetch_daily_weather(city)` accepts a `City` ORM object
with coordinates and timezone already supplied by the caller. It does not open
a database session or save anything.

```python
from app.models import City
from app.services.open_meteo import fetch_daily_weather

city = City(
    name="Jakarta",
    latitude=-6.2088,
    longitude=106.8456,
    timezone="Asia/Jakarta",
)
rows = fetch_daily_weather(city)
```

Calling this function makes a real HTTP request. It requests the seven raw
daily variables from `docs/model_io.md`, `past_days=14`, `forecast_days=1`, and
explicit city timezone, Celsius, millimeters and km/h units. It returns 15
chronological dictionaries: a Python `date` plus the seven numeric weather
columns. Current-day data is an estimated daily aggregate, not an observation
of the completed day.

The provider rejects incorrect timezone/units, incomplete or nonconsecutive
date windows, mismatched arrays, nulls, boolean/string values, NaN/infinity,
and invalid physical ranges. The entire batch fails with `ValueError`; no
partial result, zero replacement, or imputation is returned. A date-window
mismatch around local midnight may require a later retry.

HTTP status and network errors, including timeout, propagate as HTTPX errors.
The explicit 10-second HTTPX setting applies to each timeout phase, not one
overall deadline. There are no automatic retries or new dependencies.

The provider is called by `/internal/update` through the refresh service below.
Public `/forecast` still reads stored history without fetching new weather.
Merely starting the backend does not call Open-Meteo or populate `weather_daily`.

### Validate and save a daily refresh

`app.services.weather.refresh_daily_weather(session, city)` fetches and validates
the complete batch before upserting `weather_daily` by `(city_id, date)`. It
returns the number of processed dates (15), including updates, not just inserts.
The city must already have a stored ID; this function does not seed cities.

The caller must own the transaction. For example, from a configured backend:

```python
from sqlmodel import Session, select

from app.database import get_engine
from app.models import City
from app.services.weather import refresh_daily_weather

with Session(get_engine()) as session, session.begin():
    city = session.exec(select(City).where(City.name == "Jakarta")).one()
    count = refresh_daily_weather(session, city)
```

**Running this example calls the live API and writes to the configured database
on successful transaction exit.** It has not been run against Supabase as part
of this implementation.

All seven weather values, `source="open_meteo_forecast"` and a single UTC
`fetched_at` timestamp are replaced for matching dates, even if the previous
source differed. Existing record IDs, other cities and dates outside the window
are preserved. Already-loaded weather objects in the session are refreshed too.
Current-day values are still estimates, not completed-day observations.

Upstream validation/status/transport failures propagate without writing weather.
Database failures propagate as well. The function never commits or rolls back;
the caller's transaction context must roll back on failure. A successful call
alone does not make the data durable until the caller commits.
### Trigger weather and forecast updates through the endpoint

`POST /internal/update` now refreshes weather before predicting for each of the
five supported cities. Supply the existing `X-Scheduler-Secret` header matching
the backend's `SCHEDULER_SECRET`. Missing/incorrect authentication returns 401
before fetching or writing anything. There is no request body or city selector.

To try it locally, restart the backend, open `http://localhost:8000/docs`, choose
`POST /internal/update`, click **Try it out**, enter your configured scheduler
secret in the header field, then **Execute**. Do not share the secret or paste
it into committed files.

**This request makes live Open-Meteo calls and writes weather and predictions
to the database selected by DATABASE_URL, including Supabase if configured.**
Confirm the target database before executing. The five City records must exist.
The existing scheduled workflow uses the same endpoint and authentication; when
deployed, its updates will also fetch and save weather.

One successful request processes 15 weather dates per city (75 upserts total)
and three predictions per city (15 upserts total). Repeated same-day calls
update existing identities rather than duplicate them. Forecasts use the latest
14 stored dates ending on the refreshed local today, so target dates start on
local tomorrow, including Makassar's different timezone. The internal route
does not use the optional public-forecast history override.

Weather and predictions for all five cities share one transaction. Any upstream,
validation, database or inference failure returns generic 503 and rolls back
the whole request, leaving previously committed records intact. Requests fetch
the cities sequentially and also run inference; allow time for all five.
There is no automatic retry or overall request deadline added here.

Successful response:

```json
{
  "status": "ok",
  "updated_cities": ["Jakarta", "Bandung", "Surabaya", "Medan", "Makassar"],
  "message": "Daily weather and forecasts saved."
}
```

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
Weather endpoint tests use local records and a fixed clock to verify WIB/WITA,
JSON mapping, empty/error states, t+1 history selection, read-only SQL and request
input handling. Remote PostgreSQL connections and socket requests are blocked
in those tests.
Daily provider tests use HTTPX mock transport and fixed WIB/WITA clocks. They
block real network/database access and check the emitted request, row mapping,
validation failures and HTTP errors.
Refresh tests combine the real provider validator with mocked HTTP and local
SQLite storage to verify insert/update, stable IDs, isolation, same-session
freshness, failure handling and caller-owned commit/rollback. PostgreSQL upsert
SQL and UTC timestamp bindings are checked offline, not against a live server.
Internal-update integration tests exercise the real refresh/storage/model flow
with mocked upstream HTTP: all-city success, WIB/WITA anchors, repeated upserts,
auth isolation, and rollback after late-city upstream or inference failure.
