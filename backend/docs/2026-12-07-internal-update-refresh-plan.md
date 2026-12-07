# Internal Update Refresh Implementation Plan

> **For agentic workers:** Use executing-plans and test-driven-development.

**Goal:** Make the existing authenticated update endpoint fetch, validate, save
daily weather, then generate and save forecasts.

**Architecture:** Reuse refresh_daily_weather and forecast inside the existing
single transaction for all five cities. Internal updates must predict from the
newly stored history, not the app-state history override used by forecast tests.

**Tech Stack:** Existing FastAPI, SQLModel/SQLAlchemy, HTTPX and model inference.

**Spec:** User accepted connecting `/internal/update` to fetch, validate, save
and predict. This small integration continues native execution in this session.

## Design and constraints

- Reuse POST `/internal/update` and its X-Scheduler-Secret authentication.
- Preserve response fields and all-five-city transaction ownership. Update the
  success message to mention both weather and forecasts.
- For each city: find stored metadata, refresh daily weather, predict 3 days
  from stored history, save predictions. Provider validation supplies today;
  existing history selection returns the latest 14 ending today.
- On upstream, validation, inference or DB failure: existing generic 503,
  rollback weather AND predictions across all cities.
- No new endpoint, dependencies, migrations, secret disclosure, live API or
  Supabase calls, commit/push. Preserve uncommitted provider/persistence work.
- Do not change public GET /forecast behavior or the scheduler request format.
- Approaches: selected reuse of existing protected endpoint. A separate endpoint
  adds unnecessary API surface; refresh on public GET adds unexpected writes.

## Review focus

1. Authentication failure must not cause fetching or writes.
2. The model must consume refreshed history, not an old provider override.
3. Failure on the final city must roll back the earlier successful cities.
4. Repeated updates must not duplicate weather or prediction identities.
5. WIB/WITA prediction dates must start tomorrow, based on each city's today.

## Task: connect internal update

**Files:** Modify backend/app/routers/forecast.py,
backend/tests/test_forecast.py and backend/README.md.
Create backend/tests/test_internal_update.py.

**Interfaces:** Consume refresh_daily_weather(session, city) -> int and
forecast(session, city, 3); preserve InternalUpdateResponse and auth header.

- [x] Add local endpoint tests over real refresh, validation, storage and model,
  with mocked HTTP and fixed clocks. Assert 75 weather rows, 15 predictions,
  local tomorrow anchors, repeated identity stability, no stale hook, auth
  isolation, rollback on invalid/status/timeout and model failure.
- [x] Observe tests fail before implementing the route integration.
- [x] Call refresh before forecast, omit internal history override, adjust
  success message. Keep public forecast behavior unchanged.
- [x] Run targeted/full backend tests, pip check and diff check.
- [x] Document invocation via local Swagger or HTTP client, required secret,
  live-write effect, all-city scope, failure rollback and per-request duration.
- [x] Obtain one independent read-only review; resolve important findings.

## Verification and execution ledger

Use backend/.venv/Scripts/python.exe with repository PYTHONPATH and bytecode
disabled: `-m pytest tests -q -p no:cacheprovider`.
All tests use local SQLite; no live persistence is authorized by this task.
- RED: seven integration tests failed because no refresh ran and the internal
  route still selected the stale history override. Auth-only test passed.
- GREEN: all eight integration tests passed after route wiring.
- Moved authorized update/repeat coverage from the old auth test into the new
  real-refresh integration tests, keeping all tests offline.
- Full regression: 244 backend tests passed. pip check: no broken requirements.
- git diff --check passed after removing a blank EOF line in the revised auth
  test. Remaining notices are Windows LF-to-CRLF conversion warnings only.
- Scope verified: all 11 changed/untracked files remain under backend,
  including provider and persistence prerequisites; no tracked .env files.
- No live API or Supabase calls, secrets reads, commits or pushes.
- Independent review: no Critical, Important or Minor findings. Reviewer reran
  integration and public-forecast tests: 31 passed; diff check passed.
- Final scope decisions: retain existing public GET behavior, all-city
  transaction, exception policy and sequential fetching. Background execution,
  retries, overall deadlines, concurrency ordering and a shared midnight clock
  snapshot remain outside this integration. Long requests and midnight boundary
  failures remain operational limits; no live compatibility claim is made.
- Status: complete within the approved endpoint integration scope.
