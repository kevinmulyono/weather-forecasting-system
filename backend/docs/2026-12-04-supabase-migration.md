# Supabase initial migration report

Date: 4 December 2026.

The user explicitly authorized applying the previously prepared migration after
the offline schema work was completed. This supersedes the earlier no-deployment
restriction for this operation only.

## Preflight

- Local backend suite: 85 passed, one existing test-client deprecation warning.
- Target: the Supabase database configured by backend environment settings.
  No connection string, hostname, username, or password is recorded here.
- Required Supabase roles `anon` and `authenticated` exist.
- Migration role has CREATE permission on `public`; runtime search path includes
  `public`.
- No application tables, sequences, prediction index, or Alembic version table
  conflicted with this migration. Existing data did not need replacement.

## Operation

Applied Alembic `upgrade head` using `backend/alembic.ini`.
Final revision: `0001_initial_schema`.
No downgrade, stamp, seed, unrelated schema change, commit, or push was performed.

## Read-only verification

- Alembic reports exactly `0001_initial_schema`.
- `cities`, `weather_daily`, and `predictions` exist with expected columns,
  named unique/check constraints, and foreign keys with restricted deletion.
- Alembic comparison against SQLModel metadata reports no schema differences,
  including column types, defaults, and indexes.
- RLS is enabled for the three application tables and `alembic_version`.
- Neither `anon` nor `authenticated` has effective table or sequence privileges.
  No PUBLIC grants remain on the protected objects.
- Row counts: cities 0, weather_daily 0, predictions 0.
- Backend `/health`: HTTP 200, database connected, model loaded.

## Remaining work

Five-city seeding, Open-Meteo ingestion, weather queries, and prediction
persistence are not included in this deployment. No test rows were inserted to
exercise PostgreSQL constraint rejection. Backup/restore drills and a dedicated
least-privilege runtime role remain separate operational work.
