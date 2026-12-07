"""Daily provider contract tests using HTTPX transport, without remote services."""

from datetime import date, datetime, timedelta, timezone
import json
import socket
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy.engine import Engine

from app.models import City

NOW = datetime(2026, 12, 7, 16, 30, tzinfo=timezone.utc)
UNITS = {
    "time": "iso8601",
    "temperature_2m_mean": "°C",
    "temperature_2m_max": "°C",
    "temperature_2m_min": "°C",
    "precipitation_sum": "mm",
    "relative_humidity_2m_mean": "%",
    "wind_speed_10m_max": "km/h",
    "surface_pressure_mean": "hPa",
}
FIELDS = list(UNITS)[1:]


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)


def daily_payload(zone="Asia/Jakarta"):
    today = NOW.astimezone(ZoneInfo(zone)).date()
    return {
        "timezone": zone,
        "daily_units": dict(UNITS),
        "daily": {
            "time": [(today - timedelta(days=14 - i)).isoformat() for i in range(15)],
            "temperature_2m_mean": [27 + i / 10 for i in range(15)],
            "temperature_2m_max": [30 + i / 10 for i in range(15)],
            "temperature_2m_min": [25 + i / 10 for i in range(15)],
            "precipitation_sum": [i for i in range(15)],
            "relative_humidity_2m_mean": [80] * 15,
            "wind_speed_10m_max": [8] * 15,
            "surface_pressure_mean": [1010] * 15,
        },
    }


@pytest.fixture
def city():
    return City(
        name="Jakarta", latitude=-6.2088, longitude=106.8456, timezone="Asia/Jakarta"
    )


@pytest.fixture
def payload():
    return daily_payload()


@pytest.fixture(autouse=True)
def no_remote_services(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("Daily provider tests must not access network or databases")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(Engine, "connect", forbidden)


@pytest.fixture
def mock_api(monkeypatch, payload):
    clients = []

    def configure(body=payload, status=200, error=None, raw_text=None):
        from app.services import open_meteo

        calls = []

        def handler(request):
            calls.append(request)
            if error is not None:
                raise error("Simulated transport failure", request=request)
            content = raw_text if raw_text is not None else json.dumps(body)
            return httpx.Response(
                status, text=content, headers={"Content-Type": "application/json"}
            )

        client = httpx.Client(transport=httpx.MockTransport(handler))
        clients.append(client)
        monkeypatch.setattr(open_meteo.httpx, "get", client.get)
        monkeypatch.setattr(open_meteo, "datetime", FixedDatetime)
        return open_meteo.fetch_daily_weather, calls

    yield configure
    for client in clients:
        client.close()


def test_request_contract_and_date_row_conversion(mock_api, city):
    fetch, calls = mock_api()

    rows = fetch(city)

    assert len(calls) == 1
    request = calls[0]
    assert request.method == "GET"
    assert request.url.scheme == "https"
    assert request.url.host == "api.open-meteo.com"
    assert request.url.path == "/v1/forecast"
    assert dict(request.url.params) == {
        "latitude": "-6.2088", "longitude": "106.8456",
        "timezone": "Asia/Jakarta", "daily": ",".join(FIELDS),
        "past_days": "14", "forecast_days": "1",
        "temperature_unit": "celsius", "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    assert request.extensions["timeout"] == {
        "connect": 10, "read": 10, "write": 10, "pool": 10,
    }
    assert len(rows) == 15
    assert rows[0] == {
        "date": date(2026, 11, 23), "temperature_2m_mean": 27.0,
        "temperature_2m_max": 30.0, "temperature_2m_min": 25.0,
        "precipitation_sum": 0.0, "relative_humidity_2m_mean": 80.0,
        "wind_speed_10m_max": 8.0, "surface_pressure_mean": 1010.0,
    }
    assert rows[-1]["date"] == date(2026, 12, 7)
    assert rows[-1]["temperature_2m_mean"] == 28.4
    assert rows[-1]["precipitation_sum"] == 14.0
    assert all(set(row) == {"date", *FIELDS} for row in rows)
    assert all(isinstance(row[field], float) for row in rows for field in FIELDS)


@pytest.mark.parametrize("name,latitude,longitude,zone,last_day", [
    ("Jakarta", -6.2088, 106.8456, "Asia/Jakarta", date(2026, 12, 7)),
    ("Bandung", -6.9175, 107.6191, "Asia/Jakarta", date(2026, 12, 7)),
    ("Surabaya", -7.2575, 112.7521, "Asia/Jakarta", date(2026, 12, 7)),
    ("Medan", 3.5952, 98.6722, "Asia/Jakarta", date(2026, 12, 7)),
    ("Makassar", -5.1477, 119.4327, "Asia/Makassar", date(2026, 12, 8)),
])
def test_uses_supplied_city_metadata_and_local_calendar(
    mock_api, name, latitude, longitude, zone, last_day
):
    fetch, calls = mock_api(daily_payload(zone))
    city = City(name=name, latitude=latitude, longitude=longitude, timezone=zone)

    rows = fetch(city)

    assert calls[0].url.params["latitude"] == str(latitude)
    assert calls[0].url.params["longitude"] == str(longitude)
    assert calls[0].url.params["timezone"] == zone
    assert rows[-1]["date"] == last_day
    assert rows[0]["date"] == last_day - timedelta(days=14)


@pytest.mark.parametrize("field,value", [
    ("latitude", 91), ("latitude", -91), ("longitude", 181), ("longitude", -181),
    ("latitude", float("nan")), ("longitude", float("inf")),
    ("latitude", True), ("longitude", "106.8456"),
    ("timezone", "Not/A_Timezone"), ("timezone", ""), ("timezone", None),
])
def test_invalid_city_is_rejected_before_network(mock_api, city, field, value):
    fetch, calls = mock_api()
    setattr(city, field, value)

    with pytest.raises(ValueError):
        fetch(city)

    assert calls == []


@pytest.mark.parametrize("status", [301, 400, 429, 500])
def test_http_failure_is_not_an_empty_success(mock_api, city, status):
    fetch, _ = mock_api(status=status, body={"error": True, "reason": "upstream failure"})

    with pytest.raises(httpx.HTTPStatusError):
        fetch(city)


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadTimeout])
def test_network_and_timeout_errors_propagate(mock_api, city, error):
    fetch, _ = mock_api(error=error)

    with pytest.raises(error):
        fetch(city)


def test_invalid_json_has_clear_error_without_raw_payload(mock_api, city):
    fetch, _ = mock_api(raw_text="private-upstream-payload")

    with pytest.raises(ValueError, match="invalid JSON") as exc:
        fetch(city)

    assert "private-upstream-payload" not in str(exc.value)


@pytest.mark.parametrize("body", [None, [], "unexpected", 1, {}])
def test_invalid_response_structure_is_rejected(mock_api, city, body):
    fetch, _ = mock_api(body)

    with pytest.raises(ValueError):
        fetch(city)


@pytest.mark.parametrize("field", ["daily", "daily_units", "timezone"])
def test_missing_response_section_is_rejected(mock_api, payload, city, field):
    del payload[field]
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError):
        fetch(city)


def test_wrong_response_timezone_is_rejected(mock_api, payload, city):
    payload["timezone"] = "Asia/Makassar"
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError, match="timezone"):
        fetch(city)


@pytest.mark.parametrize("field", list(UNITS))
def test_wrong_units_are_rejected(mock_api, payload, city, field):
    payload["daily_units"][field] = "wrong-unit"
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError, match="units"):
        fetch(city)


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("problem", ["missing", "short", "not-array", "long"])
def test_missing_or_misaligned_weather_arrays_are_rejected(mock_api, payload, city, field, problem):
    if problem == "missing":
        del payload["daily"][field]
    elif problem == "short":
        payload["daily"][field].pop()
    elif problem == "long":
        payload["daily"][field].append(0)
    else:
        payload["daily"][field] = None
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError):
        fetch(city)


@pytest.mark.parametrize("problem", ["missing", "empty", "short", "duplicate", "reversed",
                                   "invalid", "not-array", "yesterday", "future"])
def test_incorrect_daily_dates_are_rejected(mock_api, payload, city, problem):
    times = payload["daily"]["time"]
    if problem == "missing":
        del payload["daily"]["time"]
    elif problem == "empty":
        payload["daily"]["time"] = []
    elif problem == "short":
        times.pop()
    elif problem == "duplicate":
        times[-1] = times[-2]
    elif problem == "reversed":
        times.reverse()
    elif problem == "invalid":
        times[-1] = "2026-02-30"
    elif problem == "not-array":
        payload["daily"]["time"] = "2026-12-07"
    else:
        delta = -1 if problem == "yesterday" else 1
        payload["daily"]["time"] = [
            (date.fromisoformat(day) + timedelta(days=delta)).isoformat() for day in times
        ]
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError, match="dates"):
        fetch(city)


@pytest.mark.parametrize("field", FIELDS)
@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), float("-inf")])
def test_null_and_nonfinite_values_reject_entire_batch(mock_api, payload, city, field, value):
    payload["daily"][field][10] = value
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError, match=field):
        fetch(city)


@pytest.mark.parametrize("value", ["27.0", True, [], {}, 10**400])
def test_non_numeric_or_unrepresentable_values_are_rejected(mock_api, payload, city, value):
    payload["daily"]["temperature_2m_mean"][0] = value
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError):
        fetch(city)


@pytest.mark.parametrize("field,value", [
    ("relative_humidity_2m_mean", -1), ("relative_humidity_2m_mean", 101),
    ("precipitation_sum", -0.1), ("wind_speed_10m_max", -0.1),
    ("surface_pressure_mean", 0), ("surface_pressure_mean", -1),
    ("temperature_2m_min", 29), ("temperature_2m_max", 26),
])
def test_invalid_physical_ranges_are_rejected(mock_api, payload, city, field, value):
    payload["daily"][field][0] = value
    fetch, _ = mock_api(payload)

    with pytest.raises(ValueError):
        fetch(city)
