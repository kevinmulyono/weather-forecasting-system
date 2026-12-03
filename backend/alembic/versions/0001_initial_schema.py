"""Create cities, daily weather, and versioned ML predictions.

Revision ID: 0001_initial_schema
Revises: None
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_cities_name"),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_cities_latitude"),
        sa.CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_cities_longitude"),
        schema="public",
    )
    op.create_table(
        "weather_daily",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("temperature_2m_mean", sa.Float(), nullable=False),
        sa.Column("temperature_2m_max", sa.Float(), nullable=False),
        sa.Column("temperature_2m_min", sa.Float(), nullable=False),
        sa.Column("precipitation_sum", sa.Float(), nullable=False),
        sa.Column("relative_humidity_2m_mean", sa.Float(), nullable=False),
        sa.Column("wind_speed_10m_max", sa.Float(), nullable=False),
        sa.Column("surface_pressure_mean", sa.Float(), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column(
            "fetched_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["city_id"], ["public.cities.id"],
            name="fk_weather_daily_city_id", ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("city_id", "date", name="uq_weather_daily_city_date"),
        sa.CheckConstraint(
            "relative_humidity_2m_mean BETWEEN 0 AND 100", name="ck_weather_daily_humidity"
        ),
        sa.CheckConstraint("precipitation_sum >= 0", name="ck_weather_daily_precipitation"),
        sa.CheckConstraint("wind_speed_10m_max >= 0", name="ck_weather_daily_wind"),
        sa.CheckConstraint("surface_pressure_mean > 0", name="ck_weather_daily_pressure"),
        sa.CheckConstraint(
            "temperature_2m_min <= temperature_2m_mean AND temperature_2m_mean <= temperature_2m_max",
            name="ck_weather_daily_temperature_range",
        ),
        schema="public",
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("city_id", sa.Integer(), nullable=False),
        sa.Column("origin_date", sa.Date(), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column(
            "generated_at", sa.DateTime(timezone=True),
            server_default=sa.text("now()"), nullable=False,
        ),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("model_version", sa.String(length=64), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("rain_probability", sa.Float(), nullable=False),
        sa.Column("precipitation_mm", sa.Float(), nullable=False),
        sa.Column("humidity", sa.Integer(), nullable=False),
        sa.Column("wind_speed", sa.Float(), nullable=False),
        sa.Column("weather_condition", sa.String(length=20), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["city_id"], ["public.cities.id"],
            name="fk_predictions_city_id", ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "city_id", "origin_date", "horizon", "model_name", "model_version",
            name="uq_predictions_identity",
        ),
        sa.CheckConstraint("horizon BETWEEN 1 AND 3", name="ck_predictions_horizon"),
        sa.CheckConstraint(
            "target_date = origin_date + horizon", name="ck_predictions_target_date"
        ),
        sa.CheckConstraint(
            "rain_probability BETWEEN 0 AND 1", name="ck_predictions_rain_probability"
        ),
        sa.CheckConstraint("precipitation_mm >= 0", name="ck_predictions_precipitation"),
        sa.CheckConstraint("humidity BETWEEN 0 AND 100", name="ck_predictions_humidity"),
        sa.CheckConstraint("wind_speed >= 0", name="ck_predictions_wind"),
        sa.CheckConstraint(
            "weather_condition IN ('Heavy Rain', 'Rainy', 'Cloudy', 'Clear')",
            name="ck_predictions_weather_condition",
        ),
        schema="public",
    )
    op.create_index(
        "ix_predictions_city_target_horizon", "predictions",
        ["city_id", "target_date", "horizon"], schema="public",
    )
    for table in ("cities", "weather_daily", "predictions"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE public.{table} FROM PUBLIC, anon, authenticated")
        op.execute(
            f"REVOKE ALL ON SEQUENCE public.{table}_id_seq FROM PUBLIC, anon, authenticated"
        )
    op.execute("ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC, anon, authenticated")


def downgrade() -> None:
    op.drop_index("ix_predictions_city_target_horizon", table_name="predictions", schema="public")
    op.drop_table("predictions", schema="public")
    op.drop_table("weather_daily", schema="public")
    op.drop_table("cities", schema="public")
