# Database Weather Endpoints Implementation Plan

> **For agentic workers:** Use executing-plans and test-driven-development for this approved native implementation.

**Goal:** Serve GET /cities and GET /weather/{city} from existing SQLModel tables.

**Architecture:** Add response schemas and a read-only router using the existing
session provider. Reuse the current application and database models; no
ingestion, seeds, migrations, frontend edits, or forecast changes.

**Tech Stack:** FastAPI, Pydantic, SQLModel, pytest.

**Spec:** Approved conversation behavior and `frontend/src/types/forecast.ts`.

## Approved design and global constraints

- All changes stay in backend, on `feat/database-weather-endpoints`.
- Do not call Open-Meteo, implement daily fetching, seed or modify Supabase.
- GET /cities lists stored cities in stable primary-key order, without IDs in the
  response. An empty table returns HTTP 200 with `{"cities":[]}`.
- GET /weather/{city} matches a trimmed case-insensitive city name. A missing
  city returns 404; a known city without its local today's row returns 503.
- Never substitute yesterday's data for today's summary.
- Preserve the agreed location/today/recent_history JSON field names and units.
- History covers the previous 14 local calendar dates, excludes today/future,
  and is sorted ascending. Include dates having weather or a t+1 prediction.
- Use only t+1 historical predictions, latest generated_at per date with ID
  descending as a deterministic tie-break. Missing actual/predicted values are
  null; no historical rows means an empty array.
- Database/configuration failures return generic 503 messages, never SQL or
  credentials. Invalid stored timezone is also a 503 rather than UTC fallback.
- Tests use isolated SQLite with remote connections prohibited.
- No commit, push, or automatic table creation in application code.

## Review focus

1. Empty cities, missing city, missing today's weather have distinct responses.
2. WIB/WITA midnight boundaries must select different local dates when needed.
3. Histories must not mix cities, horizons, dates, or arbitrary model versions.
4. Routes must be read-only and make no external provider requests.
5. Database failures, including dependency acquisition, must not expose secrets.

## Task: schemas, router, integration and tests

Files: create `backend/app/schemas/weather.py`,
`backend/app/routers/weather.py`, `backend/tests/test_weather.py`;
modify `backend/app/main.py` for registration and `backend/README.md` for usage.

Interfaces: response schemas `CityInfo`, `CitiesResponse`, `TodaySummary`,
`HistoryPoint`, `WeatherResponse`. Router handlers `get_cities` and `get_weather`
use the existing `app.database.get_session()` lifecycle; public API remains
exactly `/cities` and `/weather/{city}`.

- [x] Write request-level tests for exact JSON mappings, stable city order,
  empty/unseeded data, trimmed/case-insensitive names, no stale today fallback,
  timezone rollover, history window/ordering/nulls, latest t+1 with tie-break,
  city isolation, no writes/provider calls, and sanitized dependency/query errors.
- [x] Run new tests and observe failure before implementing routes.
- [x] Add response schemas and the minimal router, then register with the app.
- [x] Run new tests and full backend suite; fix actual failures.
- [x] Document empty responses, t+1 history selection, read-only scope and usage.
- [x] Perform one independent read-only final review and resolve important issues.
- [x] Verify full tests, pip check, diff check, backend-only scope and no secrets.

Run from backend with PYTHONPATH pointing to the repository root:
`.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider`.

## Execution ledger

- User approved the endpoint behavior and explicitly requested implementation.
- Baseline: 85 tests passed; existing test-client deprecation warning.
- Native execution in the existing feature branch; preserve prior merged work.
- No new dependencies required.
- Tests initially failed on missing routes/router; also corrected a test fixture
  so its seed session closes before app shutdown disposes its SQLite connection.
- First implementation run: all 20 endpoint tests passed.
- Ruling: the public city list reflects stored rows in ID order; no extra
  hardcoded fallback or duplicate city catalog is introduced. The intended
  five-city dataset remains a separately authorized seed responsibility.
- Ruling: historical selection follows latest stored t+1 as agreed; no claim
  of prospective accuracy is made for backfilled or later-generated forecasts.
- Verification: 21 endpoint tests and the complete 106-test backend suite pass.
  `pip check` and `git diff --check` pass; only the existing test-client
  deprecation warning remains.
- No remote database queries or writes, provider calls, seed, or migrations
  performed for this task.
- Final review: independent reviewer approved the read-only deliverable with no
  Critical or Important findings. Existing application/startup and forecast
  behavior remain unchanged.
- Minor (deferred): add a test where an older-timestamp prediction is inserted
  last, independently proving timestamp precedence over ID ordering. Current
  implementation orders correctly; the existing test combines both priorities.
- Ruling: seed availability, ingestion, live database enforcement and production
  performance remain outside this task. Latest stored t+1 is a display policy,
  not prospective evaluation. An unchanged startup/forecast path is not expanded
  as part of this read-only endpoint work.
- Status: complete; 106 tests passed, no remote database changes, commit or push.
