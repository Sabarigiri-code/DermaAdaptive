from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.db import Base, get_db
from app.main import app
from app.models import EnvironmentContext, User, UserProfile


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def _setup_db(tmp_path):
    db_path = tmp_path / "env_loc_test.db"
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


def test_by_location_rounds_coordinates_and_never_stores_gps(tmp_path):
    engine, Session, prev = _setup_db(tmp_path)
    try:
        db = Session()
        user = User(email="loc_user@example.com", password_hash=hash_password("pw"), full_name="Loc User", is_active=True)
        db.add(user)
        db.commit()
        db.refresh(user)
        profile = UserProfile(user_id=user.id, location_city="Chennai")
        db.add(profile)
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
                "temperature": 29.4,
                "humidity": 72.0,
                "uv_index": 6.5,
                "air_quality_index": 48,
                "weather_condition": "Clear / Real-time data from Open-Meteo",
                "source": "Open-Meteo Real-time API",
            }

        client = TestClient(app)
        with patch("app.environment.fetch_live_environment_data", side_effect=fake_fetch):
            res = client.post(
                "/api/environment/by-location",
                headers=headers,
                json={"latitude": 13.0826802, "longitude": 80.2707184},
            )
        assert res.status_code == 200
        # Rounded to 2 decimal places (~1 km) before calling provider
        assert captured == {"lat": 13.08, "lng": 80.27}

        data = res.json()["data"]
        assert data["location"] == "Approximate browser location"
        assert data["uvIndex"] == 6.5
        assert data["airQualityIndex"] == 48
        assert data["isLive"] is True

        # Precise GPS coordinates must NOT be persisted on UserProfile
        db = Session()
        prof = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
        assert prof.location_lat is None
        assert prof.location_lng is None
        assert prof.location_city == "Chennai"
        assert db.query(EnvironmentContext).filter(EnvironmentContext.user_id == user_id).count() == 1
        db.close()
    finally:
        _teardown_db(engine, prev)


def test_by_location_missing_provider_data_returns_null_not_invented(tmp_path):
    engine, Session, prev = _setup_db(tmp_path)
    try:
        db = Session()
        user = User(email="loc_unavail@example.com", password_hash=hash_password("pw"), full_name="Loc User", is_active=True)
        db.add(user)
        db.commit()
        db.refresh(user)
        headers = _auth_headers(user)
        db.close()

        client = TestClient(app)
        with patch("app.environment.fetch_live_environment_data", return_value={
            "available": False,
            "temperature": None,
            "humidity": None,
            "uv_index": None,
            "air_quality_index": None,
            "weather_condition": "Unavailable / Network timeout",
            "source": "Unavailable",
        }):
            res = client.post(
                "/api/environment/by-location",
                headers=headers,
                json={"latitude": 12.9716, "longitude": 77.5946},
            )
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["isLive"] is False
        assert data["temperature"] is None
        assert data["humidity"] is None
        assert data["uvIndex"] is None
        assert data["airQualityIndex"] is None
        assert data["source"] == "Unavailable"
    finally:
        _teardown_db(engine, prev)


def test_by_location_requires_auth_and_validates_bounds(tmp_path):
    engine, Session, prev = _setup_db(tmp_path)
    try:
        client = TestClient(app)
        r_unauth = client.post("/api/environment/by-location", json={"latitude": 13.08, "longitude": 80.27})
        assert r_unauth.status_code == 401

        db = Session()
        user = User(email="loc_bounds@example.com", password_hash=hash_password("pw"), full_name="Loc Bounds", is_active=True)
        db.add(user)
        db.commit()
        db.refresh(user)
        headers = _auth_headers(user)
        db.close()

        r_bad_lat = client.post("/api/environment/by-location", headers=headers, json={"latitude": 99.0, "longitude": 80.27})
        assert r_bad_lat.status_code == 422
        r_bad_lng = client.post("/api/environment/by-location", headers=headers, json={"latitude": 13.08, "longitude": -190.0})
        assert r_bad_lng.status_code == 422
    finally:
        _teardown_db(engine, prev)


def test_dashboard_optional_location_ui_and_privacy_disclosure():
    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    assert 'id="btn-env-use-location"' in html
    assert 'id="env-privacy-note"' in html
    assert "Open-Meteo" in html
    assert "not stored or logged" in html
    assert "function requestBrowserLocationEnvironment()" in html
    assert "enableHighAccuracy: false" in html
    assert "/api/environment/by-location" in html
    assert "'Unavailable'" in html
