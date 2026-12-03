# Initial database schema: approved design

## Intent and scope

Define the three agreed SQLModel tables and prepare the initial Alembic revision.
All changes stay in `backend`. Do not connect to or modify Supabase during this
work. Do not run online migrations, seed rows, or change existing API contracts.
The user approved the three-table design and explicitly requested migration
files only, without updating the database.

## Approach

Use SQLModel ORM models and explicit Alembic operations in a versioned migration.
The alternative, `SQLModel.metadata.create_all()` on application startup, was
rejected because it cannot manage later schema evolution and would change the
database automatically. Adding forecast-run or model-registry tables is
unnecessary for the agreed MVP.

## Tables

- `cities`: integer `id`, unique `name`, `latitude`, `longitude`, `timezone`.
- `weather_daily`: integer `id`, `city_id` foreign key, local `date`,
  `temperature_2m_mean`, `temperature_2m_max`, `temperature_2m_min`,
  `precipitation_sum`, `relative_humidity_2m_mean`, `wind_speed_10m_max`,
  `surface_pressure_mean`, `source`, and UTC-aware `fetched_at`.
- `predictions`: integer `id`, `city_id` foreign key, local `origin_date`,
  `target_date`, integer `horizon`, UTC-aware `generated_at`, `model_name`,
  `model_version`, `temperature`, `rain_probability`, `precipitation_mm`,
  integer `humidity`, `wind_speed`, and `weather_condition`.

## Implementation decisions

- Weather values are required; ingestion must handle incomplete upstream data
  before storing complete daily records. Missing prediction history remains an
  API serialization concern, not a partially populated prediction row.
- Uniqueness: weather `(city_id, date)`; predictions
  `(city_id, origin_date, horizon, model_name, model_version)`.
- Keep ORM database models separate from existing Pydantic API response schemas.
- Use named database constraints for humidity 0–100, rain probability 0–1,
  nonnegative precipitation/wind, positive pressure, coordinate bounds,
  minimum ≤ mean ≤ maximum temperature, horizon 1–3, and the four weather
  condition values. PostgreSQL enforces `target_date = origin_date + horizon`.
- Foreign keys prevent orphan rows and prevent implicit deletion of history
  when deleting a city. No cascading delete.
- Use ORM relationships from a city to its weather/predictions and back.
- Timestamps have UTC-aware Python defaults and PostgreSQL server defaults.
- The migration enables RLS and revokes table access from Supabase `anon` and
  `authenticated` roles and PUBLIC, including the Alembic version table.
  Application-table sequences are protected too.
  No public policies, grants, or new runtime roles.
- No seeds, ingestion, upsert implementation, endpoints, or ML changes.
- Duplicate identity errors remain database constraint errors; retry/update
  behavior will be implemented in the later persistence service.

## Verification and limits

Test local ORM persistence, relationships, uniqueness, foreign keys, and portable
constraints with isolated SQLite databases. PostgreSQL-specific date constraints
and security statements are verified in offline PostgreSQL SQL generation.
Check migration metadata matches ORM metadata, including defaults and indexes.
Never use the actual Supabase URL for tests or autogeneration.
Offline SQL compilation is not proof that PostgreSQL has applied the revision.
No commit or push is authorized by this schema task.
