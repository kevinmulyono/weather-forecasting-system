BEGIN;

CREATE TABLE public.alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_initial_schema

CREATE TABLE public.cities (
    id SERIAL NOT NULL,
    name VARCHAR(64) NOT NULL,
    latitude FLOAT NOT NULL,
    longitude FLOAT NOT NULL,
    timezone VARCHAR(64) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT uq_cities_name UNIQUE (name),
    CONSTRAINT ck_cities_latitude CHECK (latitude BETWEEN -90 AND 90),
    CONSTRAINT ck_cities_longitude CHECK (longitude BETWEEN -180 AND 180)
);

CREATE TABLE public.weather_daily (
    id SERIAL NOT NULL,
    city_id INTEGER NOT NULL,
    date DATE NOT NULL,
    temperature_2m_mean FLOAT NOT NULL,
    temperature_2m_max FLOAT NOT NULL,
    temperature_2m_min FLOAT NOT NULL,
    precipitation_sum FLOAT NOT NULL,
    relative_humidity_2m_mean FLOAT NOT NULL,
    wind_speed_10m_max FLOAT NOT NULL,
    surface_pressure_mean FLOAT NOT NULL,
    source VARCHAR(64) NOT NULL,
    fetched_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_weather_daily_city_id FOREIGN KEY(city_id) REFERENCES public.cities (id) ON DELETE RESTRICT,
    CONSTRAINT uq_weather_daily_city_date UNIQUE (city_id, date),
    CONSTRAINT ck_weather_daily_humidity CHECK (relative_humidity_2m_mean BETWEEN 0 AND 100),
    CONSTRAINT ck_weather_daily_precipitation CHECK (precipitation_sum >= 0),
    CONSTRAINT ck_weather_daily_wind CHECK (wind_speed_10m_max >= 0),
    CONSTRAINT ck_weather_daily_pressure CHECK (surface_pressure_mean > 0),
    CONSTRAINT ck_weather_daily_temperature_range CHECK (temperature_2m_min <= temperature_2m_mean AND temperature_2m_mean <= temperature_2m_max)
);

CREATE TABLE public.predictions (
    id SERIAL NOT NULL,
    city_id INTEGER NOT NULL,
    origin_date DATE NOT NULL,
    target_date DATE NOT NULL,
    horizon INTEGER NOT NULL,
    generated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    model_name VARCHAR(128) NOT NULL,
    model_version VARCHAR(64) NOT NULL,
    temperature FLOAT NOT NULL,
    rain_probability FLOAT NOT NULL,
    precipitation_mm FLOAT NOT NULL,
    humidity INTEGER NOT NULL,
    wind_speed FLOAT NOT NULL,
    weather_condition VARCHAR(20) NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT fk_predictions_city_id FOREIGN KEY(city_id) REFERENCES public.cities (id) ON DELETE RESTRICT,
    CONSTRAINT uq_predictions_identity UNIQUE (city_id, origin_date, horizon, model_name, model_version),
    CONSTRAINT ck_predictions_horizon CHECK (horizon BETWEEN 1 AND 3),
    CONSTRAINT ck_predictions_target_date CHECK (target_date = origin_date + horizon),
    CONSTRAINT ck_predictions_rain_probability CHECK (rain_probability BETWEEN 0 AND 1),
    CONSTRAINT ck_predictions_precipitation CHECK (precipitation_mm >= 0),
    CONSTRAINT ck_predictions_humidity CHECK (humidity BETWEEN 0 AND 100),
    CONSTRAINT ck_predictions_wind CHECK (wind_speed >= 0),
    CONSTRAINT ck_predictions_weather_condition CHECK (weather_condition IN ('Heavy Rain', 'Rainy', 'Cloudy', 'Clear'))
);

CREATE INDEX ix_predictions_city_target_horizon ON public.predictions (city_id, target_date, horizon);

ALTER TABLE public.cities ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.cities FROM PUBLIC, anon, authenticated;

REVOKE ALL ON SEQUENCE public.cities_id_seq FROM PUBLIC, anon, authenticated;

ALTER TABLE public.weather_daily ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.weather_daily FROM PUBLIC, anon, authenticated;

REVOKE ALL ON SEQUENCE public.weather_daily_id_seq FROM PUBLIC, anon, authenticated;

ALTER TABLE public.predictions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.predictions FROM PUBLIC, anon, authenticated;

REVOKE ALL ON SEQUENCE public.predictions_id_seq FROM PUBLIC, anon, authenticated;

ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.alembic_version FROM PUBLIC, anon, authenticated;

INSERT INTO public.alembic_version (version_num) VALUES ('0001_initial_schema') RETURNING public.alembic_version.version_num;

COMMIT;
