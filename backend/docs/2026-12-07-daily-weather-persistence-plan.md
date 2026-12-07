# Daily Weather Persistence Implementation Plan

> **For agentic workers:** Use executing-plans and test-driven-development for the approved native execution.

**Goal:** Add validated weather refresh/upsert without running it on Supabase.

**Architecture:** Extend the existing weather service with one function that
fetches a fully validated batch, then upserts the existing WeatherDaily ORM table.
Reuse the provider and caller-owned transaction pattern; do not duplicate
validation or alter endpoints.

**Tech Stack:** SQLModel, SQLAlchemy PostgreSQL/SQLite upsert, existing HTTPX provider, pytest.

**Spec:** Approved conversation design and the provider contract in
`backend/docs/2026-12-07-open-meteo-daily-plan.md`.

## Approved design and global constraints

- Continue on `feat/open-meteo-daily-provider`, preserving its uncommitted work.
- All changes remain in backend. No dependencies, migrations, seeds, commit/push,
  endpoint integration, scheduler changes, or actual Supabase writes.
- Add `refresh_daily_weather(session: Session, city: City) -> int`.
- Require a stored city ID; do not implicitly insert a City.
- Fetch and validate the entire 15-row batch with `fetch_daily_weather(city)`
  before issuing any weather write.
- Upsert on `(city_id, date)`, using the existing named constraint
  `uq_weather_daily_city_date` on PostgreSQL and matching columns on SQLite.
- Set `source="open_meteo_forecast"` and one UTC-aware `fetched_at` per batch.
- Update all seven weather values and source/fetched_at on conflict; preserve
  record IDs, unrelated cities, and dates outside the refreshed window.
- Return the number of processed date records, not a count of newly inserted rows.
- Never commit or roll back the caller's transaction inside this function.
  Upstream errors propagate; caller rollback handles database failures.
- Do not wipe, truncate or replace the complete weather table.

## Review focus

1. Invalid upstream data must not partially overwrite valid stored weather.
2. Repeat refreshes must update existing IDs, not duplicate dates.
3. Unrelated cities and older history must remain untouched.
4. Caller rollback must undo the refresh, including updates to existing rows.
5. ORM objects already loaded in the same session must reflect refreshed values.

## Task: refresh service and transaction tests

**Files:**
- Modify `backend/app/services/weather.py`.
- Create `backend/tests/test_weather_refresh.py`.
- Update `backend/README.md`.

**Interfaces:**
- Consumes the existing City, WeatherDaily and fetch_daily_weather contracts.
- Produces `refresh_daily_weather(session: Session, city: City) -> int`.
- PostgreSQL SQL uses the named conflict constraint. SQLite is for isolated tests.
- Use ORM RETURNING with populate_existing when consuming upsert results so
  subsequent same-session queries do not serve old identity-map values.

- [x] Write tests with local SQLite and real provider validation over mocked HTTP
  for 15-row insert, metadata, repeated updates and stable IDs, city/date isolation,
  existing-session coherence, transient-city rejection, upstream failure and
  invalid final-row rejection without writes, caller commit and rollback.
- [x] Add a PostgreSQL compilation assertion for named conflict handling,
  updated fields and RETURNING; no remote database connection.
- [x] Run the new tests before implementation and observe the missing function fail.
- [x] Implement the function using existing dialect imports and batch validation.
- [x] Run the new tests and complete backend suite.
- [x] Document explicit transaction use, no automatic integration, refresh source
  replacement semantics, and no live persistence performed.
- [x] Obtain one independent read-only final review and resolve important issues.
- [x] Verify pip check, diff check, backend-only scope and no tracked secrets.

## Verification

From backend with PYTHONPATH pointing to the repository root:
`.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider`.
Run `python -m pip check` and `git diff --check`. All persistence tests must
remain local; no real Open-Meteo or Supabase calls.

## Execution

Native implementation in this session was approved, followed by one review.
The existing provider changes are prerequisites, not user work to discard.
Actual Supabase refresh requires a
separate explicit instruction.

## Execution ledger

- RED: all 10 refresh tests failed because refresh_daily_weather did not exist.
- GREEN: 10 tests passed with real provider validation, mocked HTTP and local DB.
- Test harness corrections: reload expired ORM objects before taking snapshots;
  match uppercase SQL in the database-failure injector. Production was unchanged.
- No existing callers, routes, models, configuration or exports require changes.
- Full regression: 236 backend tests passed, including 10 refresh tests.
- pip check: no broken requirements. git diff --check passed, with existing
  Windows LF-to-CRLF notices only.
- Scope check: seven changed/untracked files, all under backend, including the
  preserved provider prerequisites. No tracked .env files.
- No live API/database calls, endpoint/scheduler changes, commits or pushes.
- Independent read-only review: no Critical, Important or Minor findings;
  reviewer independently reran all 10 refresh tests successfully.
- Live PostgreSQL/provider compatibility remains unverified. Concurrent refresh
  ordering and refreshing loaded relationship collections are not introduced;
  individual loaded weather objects are covered.
- Status: complete within the approved internal refresh scope.
