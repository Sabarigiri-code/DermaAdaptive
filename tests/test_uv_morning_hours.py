import json
import re
import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.db import Base, get_db
from app.environment import fetch_live_environment_data
from app.main import app
from app.models import EnvironmentContext, User, UserProfile


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def _setup_db(tmp_path):
    db_path = tmp_path / "uv_morning_test.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    prev_override = app.dependency_overrides.get(get_db)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    return engine, Session, prev_override


def _teardown_db(engine, prev_override):
    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    else:
        app.dependency_overrides.pop(get_db, None)
    engine.dispose()


def _auth_headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.email)}"}


def _mock_response(status_code: int, payload: dict):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = payload
    return resp


def test_fetch_live_environment_requests_auto_timezone_and_parses_uv_safely():
    requested_urls = []

    def fake_get(url):
        requested_urls.append(url)
        if "air-quality-api" in url:
            return _mock_response(200, {"current": {"us_aqi": 54}})
        return _mock_response(
            200,
            {
                "timezone": "America/New_York",
                "current": {
                    "temperature_2m": 18.4,
                    "relative_humidity_2m": 62.0,
                    "uv_index": 0,
                    "weather_code": 1,
                },
            },
        )

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.get.side_effect = fake_get

    with patch("app.environment.httpx.Client", return_value=mock_client):
        result = fetch_live_environment_data(40.71, -74.01)

    assert any("timezone=auto" in url for url in requested_urls)
    assert result["available"] is True
    assert result["timezone"] == "America/New_York"
    assert result["temperature"] == 18.4
    assert result["humidity"] == 62.0
    assert result["uv_index"] == 0.0
    assert result["air_quality_index"] == 54

    # Invalid / out-of-range UV and unsafe timezone must sanitize to None
    def fake_get_bad(_url):
        if "air-quality-api" in _url:
            return _mock_response(200, {"current": {"us_aqi": 41}})
        return _mock_response(
            200,
            {
                "timezone": "../bad/zone",
                "current": {
                    "temperature_2m": 22.0,
                    "relative_humidity_2m": 55.0,
                    "uv_index": 25.0,
                },
            },
        )

    mock_client.get.side_effect = fake_get_bad
    with patch("app.environment.httpx.Client", return_value=mock_client):
        bad_res = fetch_live_environment_data(13.08, 80.27)

    assert bad_res["available"] is True
    assert bad_res["timezone"] is None
    assert bad_res["uv_index"] is None
    assert bad_res["temperature"] == 22.0
    assert bad_res["humidity"] == 55.0
    assert bad_res["air_quality_index"] == 41


@pytest.mark.parametrize("bad_uv", [-0.5, 20.1, "bad", True, None])
def test_fetch_live_environment_rejects_invalid_uv_values(bad_uv):
    def fake_get(url):
        if "air-quality-api" in url:
            return _mock_response(200, {"current": {"us_aqi": 30}})
        return _mock_response(
            200,
            {
                "timezone": "UTC",
                "current": {
                    "temperature_2m": 20.0,
                    "relative_humidity_2m": 50.0,
                    "uv_index": bad_uv,
                },
            },
        )

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.get.side_effect = fake_get

    with patch("app.environment.httpx.Client", return_value=mock_client):
        res = fetch_live_environment_data(51.51, -0.13)

    assert res["uv_index"] is None
    assert res["timezone"] == "UTC"
    assert res["air_quality_index"] == 30


def test_by_location_and_current_endpoints_expose_timezone_without_storing_gps(tmp_path):
    engine, Session, prev = _setup_db(tmp_path)
    try:
        db = Session()
        user = User(
            email="uv_tz_user@example.com",
            password_hash=hash_password("pw"),
            full_name="UV TZ User",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        db.add(UserProfile(user_id=user.id, location_city="London"))
        db.commit()
        user_id = user.id
        headers = _auth_headers(user)
        db.close()

        captured = {}

        def fake_fetch(lat, lng):
            captured["lat"] = lat
            captured["lng"] = lng
            return {
                "available": True,
                "temperature": 11.2,
                "humidity": 80.0,
                "uv_index": 2.3,
                "air_quality_index": 28,
                "weather_condition": "Clear / Real-time data from Open-Meteo",
                "source": "Open-Meteo Real-time API",
                "timezone": "Europe/London",
            }

        client = TestClient(app)
        with patch("app.environment.fetch_live_environment_data", side_effect=fake_fetch):
            r_loc = client.post(
                "/api/environment/by-location",
                headers=headers,
                json={"latitude": 51.50735, "longitude": -0.12776},
            )
            assert r_loc.status_code == 200
            assert captured == {"lat": 51.51, "lng": -0.13}
            r_cur = client.get("/api/environment/current", headers=headers)

        loc_data = r_loc.json()["data"]
        assert loc_data["timezone"] == "Europe/London"
        assert loc_data["uvIndex"] == 2.3
        assert loc_data["airQualityIndex"] == 28

        assert r_cur.status_code == 200
        cur_data = r_cur.json()["data"]
        assert cur_data["timezone"] == "Europe/London"
        assert cur_data["uvIndex"] == 2.3

        # Legacy mock without timezone key still works cleanly
        with patch(
            "app.environment.fetch_live_environment_data",
            return_value={
                "available": True,
                "temperature": 25.0,
                "humidity": 60.0,
                "uv_index": 4.0,
                "air_quality_index": 45,
                "weather_condition": "Clear",
                "source": "Open-Meteo Real-time API",
            },
        ):
            r_legacy = client.post(
                "/api/environment/by-location",
                headers=headers,
                json={"latitude": 13.08, "longitude": 80.27},
            )
        assert r_legacy.status_code == 200
        assert r_legacy.json()["data"]["timezone"] is None

        # Precise GPS coordinates must remain unstored
        db = Session()
        prof = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
        assert prof.location_lat is None
        assert prof.location_lng is None
        assert db.query(EnvironmentContext).filter(EnvironmentContext.user_id == user_id).count() == 3
        db.close()
    finally:
        _teardown_db(engine, prev)


def test_dashboard_uv_morning_boundaries_timezones_and_missing_data():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not available in environment")

    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    block = re.search(
        r"(const UV_MORNING_START_MINUTES[\s\S]*?function renderEnvironmentData\(env\)\s*\{[\s\S]*?\n    \})",
        html,
    )
    assert block is not None, "Expected UV morning helper block in static/dashboard.html"

    node_code = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

function makeEl() {
  return {
    innerText: '',
    style: {},
    attrs: {},
    setAttribute(k, v) { this.attrs[k] = v; },
  };
}

const elements = {
  'env-location-text': makeEl(),
  'env-temp': makeEl(),
  'env-hum': makeEl(),
  'env-uv': makeEl(),
  'env-aqi': makeEl(),
  'env-source-pill': makeEl(),
};

const ctx = {
  document: { getElementById(id) { return elements[id] || null; } },
  parseApiDate(value) {
    if (!value) return new Date();
    const raw = String(value).trim();
    const hasTz = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw);
    return new Date(hasTz ? raw : raw.replace(' ', 'T') + 'Z');
  },
  Date, Number, String, Intl, Math,
};
vm.createContext(ctx);
vm.runInContext(__SCRIPT_JSON__, ctx);

// 1. Morning boundaries in Asia/Kolkata (UTC+05:30)
// 05:59 IST == 00:29Z (outside morning)
let res = ctx.resolveUvDisplay({
  uvIndex: 5.5,
  timezone: 'Asia/Kolkata',
  recordedAt: '2026-12-29T00:29:00Z',
  isLive: true,
}, new Date('2026-12-29T04:00:00Z'), 'UTC');
assert.equal(res.isMorning, false);
assert.equal(res.hour, 5);
assert.equal(res.minute, 59);
assert.equal(res.mode, 'outside_morning');
assert.equal(res.text, 'UV shown during morning hours');

// 06:00 IST == 00:30Z (inclusive start)
res = ctx.resolveUvDisplay({
  uvIndex: 4.5,
  timezone: 'Asia/Kolkata',
  recordedAt: '2026-12-29T00:30:00Z',
  isLive: true,
}, new Date('2026-12-29T18:00:00Z'), 'America/New_York');
assert.equal(res.isMorning, true);
assert.equal(res.hour, 6);
assert.equal(res.minute, 0);
assert.equal(res.mode, 'value');
assert.equal(res.text, '4.5');
assert.equal(res.timeZoneSource, 'provider_timezone');

// 11:59 IST == 06:29Z (inclusive end)
res = ctx.resolveUvDisplay({
  uvIndex: 7.2,
  timezone: 'Asia/Kolkata',
  recordedAt: '2026-12-29T06:29:00Z',
  isLive: true,
}, new Date('2026-12-29T20:00:00Z'), 'UTC');
assert.equal(res.isMorning, true);
assert.equal(res.hour, 11);
assert.equal(res.minute, 59);
assert.equal(res.mode, 'value');
assert.equal(res.text, '7.2');

// 12:00 IST == 06:30Z (outside morning)
res = ctx.resolveUvDisplay({
  uvIndex: 8.1,
  timezone: 'Asia/Kolkata',
  recordedAt: '2026-12-29T06:30:00Z',
  isLive: true,
}, new Date('2026-12-29T03:00:00Z'), 'UTC');
assert.equal(res.isMorning, false);
assert.equal(res.hour, 12);
assert.equal(res.minute, 0);
assert.equal(res.mode, 'outside_morning');
assert.equal(res.text, 'UV shown during morning hours');

// 2. Other times: midnight, evening, late night
for (const iso of ['2026-12-28T18:30:00Z', '2026-12-29T13:00:00Z', '2026-12-29T18:29:00Z']) {
  res = ctx.resolveUvDisplay({
    uvIndex: 6.0,
    timezone: 'Asia/Kolkata',
    recordedAt: iso,
    isLive: true,
  }, new Date('2026-12-29T04:00:00Z'), 'UTC');
  assert.equal(res.mode, 'outside_morning');
  assert.equal(res.text, 'UV shown during morning hours');
}

// 3. Same UTC instant in different selected location timezones (independent of server timezone)
// 2026-12-29T13:00:00Z -> 08:00 EST (morning) vs 18:30 IST (evening)
const nyMorning = ctx.resolveUvDisplay({
  uvIndex: 3.1,
  timezone: 'America/New_York',
  recordedAt: '2026-12-29T13:00:00Z',
  isLive: true,
}, new Date('2026-12-29T13:00:00Z'), 'Asia/Kolkata');
assert.equal(nyMorning.mode, 'value');
assert.equal(nyMorning.text, '3.1');
assert.equal(nyMorning.hour, 8);

const istEvening = ctx.resolveUvDisplay({
  uvIndex: 3.1,
  timezone: 'Asia/Kolkata',
  recordedAt: '2026-12-29T13:00:00Z',
  isLive: true,
}, new Date('2026-12-29T13:00:00Z'), 'America/New_York');
assert.equal(istEvening.mode, 'outside_morning');
assert.equal(istEvening.text, 'UV shown during morning hours');

// 2026-12-29T03:00:00Z -> 08:30 IST (morning) vs 22:00 EST (night)
const istMorning = ctx.resolveUvDisplay({
  uvIndex: 2.4,
  timezone: 'Asia/Kolkata',
  recordedAt: '2026-12-29T03:00:00Z',
  isLive: true,
}, new Date('2026-12-29T03:00:00Z'), 'America/New_York');
assert.equal(istMorning.mode, 'value');
assert.equal(istMorning.text, '2.4');

const nyNight = ctx.resolveUvDisplay({
  uvIndex: 2.4,
  timezone: 'America/New_York',
  recordedAt: '2026-12-29T03:00:00Z',
  isLive: true,
}, new Date('2026-12-29T03:00:00Z'), 'Asia/Kolkata');
assert.equal(nyNight.mode, 'outside_morning');
assert.equal(nyNight.text, 'UV shown during morning hours');

// 4. Fallback to browser timezone when provider timezone is missing or invalid
const fallbackMorning = ctx.resolveUvDisplay({
  uvIndex: 3.7,
  timezone: null,
  recordedAt: '2026-12-29T16:00:00Z',
  isLive: true,
}, new Date('2026-12-29T16:00:00Z'), 'America/Los_Angeles'); // 08:00 PST
assert.equal(fallbackMorning.timeZoneSource, 'browser_timezone');
assert.equal(fallbackMorning.timeZone, 'America/Los_Angeles');
assert.equal(fallbackMorning.mode, 'value');
assert.equal(fallbackMorning.text, '3.7');

const invalidTzFallback = ctx.resolveUvDisplay({
  uvIndex: 3.7,
  timezone: 'Invalid/Zone_Name',
  recordedAt: '2026-12-29T16:00:00Z',
  isLive: true,
}, new Date('2026-12-29T16:00:00Z'), 'UTC'); // 16:00 UTC
assert.equal(invalidTzFallback.timeZoneSource, 'browser_timezone');
assert.equal(invalidTzFallback.mode, 'outside_morning');
assert.equal(invalidTzFallback.text, 'UV shown during morning hours');

// 5. Missing/invalid UV during morning -> "Unavailable.", valid 0 -> "0"
const zeroUv = ctx.resolveUvDisplay({
  uvIndex: 0,
  timezone: 'UTC',
  recordedAt: '2026-12-29T06:10:00Z',
  isLive: true,
});
assert.equal(zeroUv.mode, 'value');
assert.equal(zeroUv.text, '0');

for (const badUv of [null, undefined, '', 'NaN', NaN, Infinity, -1, 21, true]) {
  const missing = ctx.resolveUvDisplay({
    uvIndex: badUv,
    timezone: 'UTC',
    recordedAt: '2026-12-29T09:00:00Z',
    isLive: true,
  });
  assert.equal(missing.mode, 'unavailable');
  assert.equal(missing.text, 'Unavailable.');
}

const staleNonLive = ctx.resolveUvDisplay({
  uvIndex: 5.5,
  timezone: 'UTC',
  recordedAt: '2026-12-29T09:00:00Z',
  isLive: false,
});
assert.equal(staleNonLive.mode, 'unavailable');
assert.equal(staleNonLive.text, 'Unavailable.');

// Missing UV outside morning still shows morning-only message
const missingEvening = ctx.resolveUvDisplay({
  uvIndex: null,
  timezone: 'UTC',
  recordedAt: '2026-12-29T18:00:00Z',
  isLive: false,
});
assert.equal(missingEvening.mode, 'outside_morning');
assert.equal(missingEvening.text, 'UV shown during morning hours');

// 6. renderEnvironmentData keeps temperature, humidity, and AQI unchanged
ctx.renderEnvironmentData({
  location: 'Approximate browser location',
  temperature: 29.4,
  humidity: 72,
  uvIndex: 6.5,
  airQualityIndex: 48,
  timezone: 'Asia/Kolkata',
  recordedAt: '2026-12-29T10:30:00Z', // 16:00 IST
  isLive: true,
  source: 'Open-Meteo Real-time API',
});
assert.equal(elements['env-temp'].innerText, '29.4°C');
assert.equal(elements['env-hum'].innerText, '72%');
assert.equal(elements['env-aqi'].innerText, 48);
assert.equal(elements['env-uv'].innerText, 'UV shown during morning hours');
assert.equal(elements['env-uv'].attrs['data-uv-mode'], 'outside_morning');
assert.equal(elements['env-source-pill'].innerText, 'Open-Meteo Real-time API');
assert.match(elements['env-location-text'].innerText, /Approximate browser location/);

console.log('ALL_UV_MORNING_JS_CHECKS_PASSED');
""".replace("__SCRIPT_JSON__", json.dumps(block.group(1)))

    proc = subprocess.run([node, "-"], input=node_code, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Node test failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    assert "ALL_UV_MORNING_JS_CHECKS_PASSED" in proc.stdout


def test_dashboard_uv_keeps_no_background_gps_and_privacy_note():
    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    assert "watchPosition" not in html
    assert "enableHighAccuracy: false" in html
    assert "not stored or logged" in html
    assert "UV shown during morning hours" in html
    assert "Unavailable." in html
