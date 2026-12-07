# Execution ledger: 2026-12-04-initial-schema-plan.md

- Baseline: 37 tests passed; existing test-client deprecation warning.
- Pre-flight: Task 2 consumes Task 1's registered SQLModel metadata; migration
  operations must match model columns, constraints, defaults and indexes.
- Ruling: keep working in the existing `db/initial_migrations` checkout and keep
  progress artifacts under `backend/docs`, preserving uncommitted connection
  work. A new worktree would omit these prerequisite files. No commit or push.
- Ruling: no live database inspection, online migration, autogeneration against
  Supabase, or seed execution. PostgreSQL-specific verification is offline only;
  successful SQL generation cannot prove a PostgreSQL deployment will succeed.
- Task 1: complete. Model tests failed with missing `app.models` before
  implementation, then all 38 model tests passed.
- Task 2: complete. Nine migration tests failed before implementation; after
  installing Alembic and preparing the revision/artifact, the complete backend
  suite passed: 84 tests, one existing test-client deprecation warning.
- Verification: `pip check` passed; `alembic heads` reports exactly
  `0001_initial_schema (head)`. Offline tests block Engine/driver connections.
- Ruling: revoke sequence access from PUBLIC/anon/authenticated as well as table
  access to avoid leaving public sequence privileges behind. Roles are the
  existing Supabase roles; no new roles are created. A non-Supabase PostgreSQL
  deployment must provision equivalent roles before using this revision.
- Final review: independent reviewer found one Important issue: the Alembic
  version table needed the same public-access protection as application tables.
- Final: fixed version-table exposure. The new
  `test_migration_version_record_is_not_exposed_to_public_api_roles` failed first,
  then passed after adding RLS/revocations and updating the offline SQL artifact.
  Full suite: 85 passed, one existing test-client deprecation warning.
- Final: Ruling: live PostgreSQL behavior, actual roles/grants/search paths,
  explicit naive timestamps and IANA timezone validation, semantic mapping of
  upstream city IDs, persistence/upserts/concurrency/performance, and earlier
  connection-module work remain outside this schema-only verification. Defaults,
  constraints, and offline output are tested; ingestion must validate inputs and
  an authorized PostgreSQL staging run must verify deployment behavior.
- Final review: no remaining Critical/Important findings after the single fix
  pass. No Minor findings. No online migration, seed, commit, or push executed.
- Final verification: 85 tests passed; pip check and git diff --check passed;
  all 21 changed/untracked files are under backend; .env is untracked.

## Subsequent authorized deployment

On 4 December 2026 the user explicitly requested migration to Supabase.
Preflight found no conflicting target objects and revision base. Applied
`upgrade head`; read-only PostgreSQL verification confirmed revision
`0001_initial_schema`, ORM parity, constraints, RLS, and public-role restrictions.
All application tables remain empty. Live `/health` returned HTTP 200 with the
database connected and model loaded. See `2026-12-04-supabase-migration.md`.
No seed, downgrade, commit, or push was performed.
- Ruling: ORM models use PostgreSQL's default public schema implicitly so local
  SQLite tests remain portable; migration operations qualify `public` explicitly.
  Deployments must keep the runtime search path pointed at public.
