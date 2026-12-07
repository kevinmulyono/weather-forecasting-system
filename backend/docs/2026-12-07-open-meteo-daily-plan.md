# Open-Meteo Daily Provider Implementation Plan

> **For agentic workers:** Use executing-plans and test-driven-development to implement this plan in the current session.

**Goal:** Fetch and validate daily Open-Meteo input without database writes.

**Architecture:** Add one synchronous provider module using the installed HTTPX
dependency and the existing City model and RAW_WEATHER_COLS contract. Keep
retrieval separate from persistence, endpoints and inference orchestration.

**Tech Stack:** Python, HTTPX, existing SQLModel City metadata, pytest.

**Spec:** The approved design below and `docs/model_io.md` (repository root).

## Approved design

- Function `fetch_daily_weather(city: City)` accepts stored city metadata.
- Request `https://api.open-meteo.com/v1/forecast` with the seven daily variables,
  `past_days=14`, `forecast_days=1`, explicit city timezone and °C/mm/km/h units.
- Return 15 ascending date records, each containing a Python `date` and the seven
  raw weather columns, suitable for later persistence and ML input.
- Validate response structure, dates, units, array lengths, nulls and non-finite
  values. Never replace missing values with zero or claim stale input is current.
- Handle API failures and timeout explicitly. Test without a live network.
- No new dependencies, database writes, upserts, seeds, migrations, endpoint or
  scheduler changes, commits or pushes.
- All modified files stay inside backend, on `feat/open-meteo-daily-provider`.

## Implementation decisions

- Use synchronous HTTPX with an explicit 10-second timeout configuration.
  Propagate HTTPX HTTP/network/timeout errors for existing callers to handle.
  Do not add automatic retries or an Open-Meteo SDK.
- Use the supplied City coordinates/timezone; never re-query a database or
  substitute a hardcoded location. Reject invalid coordinates/timezones before
  making the request.
- Require matching response timezone and exact daily units:
  `time=iso8601`, temperatures `°C`, precipitation `mm`, humidity `%`, wind `km/h`,
  pressure `hPa`.
- Require the complete consecutive window from local today minus 14 through
  local today. Reject missing, duplicate, unordered, malformed or stale dates.
- Reject the whole batch if any required value is null, nonnumeric, boolean,
  NaN or infinity. Raise ValueError with a clear field/date or structure message,
  not a raw payload. No partial data or imputation in this provider.
- Validate minimum ≤ mean ≤ maximum temperature, humidity 0–100, nonnegative
  precipitation/wind, and positive surface pressure.
- Current-day daily values remain model-based daily estimates, not final
  observations. This provider does not fix existing forecast anchor behavior
  until the integration task explicitly connects it to that flow.

## Review focus

1. A response for the wrong date/timezone must not become ML input.
2. Arrays with unequal lengths must not silently truncate or mix dates.
3. Nulls and non-finite numbers must not reach persistence or JSON responses.
4. HTTP failures must not look like a successful empty result.
5. Retrieval must have no database or endpoint side effects.

## Task: implement and verify the daily provider

**Files:**
- Create `backend/app/services/open_meteo.py`.
- Create `backend/tests/test_open_meteo.py`.
- Update `backend/README.md`.

**Interfaces:**
- Consumes `app.models.City` and `ml.src.features.RAW_WEATHER_COLS`.
- Produces `fetch_daily_weather(city: City) -> list[dict]`.
- Malformed/invalid input or response raises ValueError; HTTP failures preserve
  the existing HTTPX exception hierarchy.

- [x] Write tests for request coordinates/timezone/variables/units/timeout,
  15-row conversion, WIB/WITA rollover, and all validation/error cases above.
  Use HTTPX mock transport with a fixed clock; prohibit real network access.
- [x] Run new tests before implementation and observe the missing provider fail.
- [x] Implement the provider using existing dependencies and contract names.
- [x] Run provider and full backend tests; confirm existing endpoints unchanged.
- [x] Document direct use, failures, strict incomplete-batch policy and no writes.
- [x] Obtain one independent read-only review and resolve important findings.
- [x] Run pip check, diff check, and verify backend-only changes with no secrets.

## Verification

From backend with PYTHONPATH pointing to the repository root:
`.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider`.
Expected: the provider tests and existing backend suite pass without live API
or Supabase calls. Run `python -m pip check` and `git diff --check` too.

## Execution

Native implementation approved by the user, followed by one independent review.
The deliverable is one provider module with no persistence effects.

## Execution ledger

- Baseline: 107 backend tests passed.
- Pre-flight: one task, no shared task interfaces. Existing endpoints/services
  remain unchanged; the new provider consumes the established seven-column list.
- Working in the user's requested feature branch. Keep all artifacts in backend
  and do not create another worktree, commit, or push.
- RED: request/conversion test failed because the provider did not exist.
- GREEN: all 119 new provider tests pass with mocked HTTP transport and blocked
  network/database connections.
- Verification: full backend suite 226 passed; pip check and git diff --check
  passed. Only the provider, tests, README and this plan are changed.
- No live Open-Meteo calls or Supabase operations were performed.
- Independent review: no Critical, Important or Minor findings. Reviewer reran
  all 119 provider tests successfully and confirmed diff check passes.
- Strict timezone spelling, midnight-window rejection and current-day estimates
  follow the approved design. Extra plausibility limits, retries and persistence
  remain outside scope; live API compatibility has not been tested.
- Status: complete. Full suite 226 passed; no live API/database operations,
  endpoint integration, commit or push.
