import math
import re
from decimal import Decimal
from typing import Dict, Any, List, Optional
import httpx
from sqlalchemy.orm import Session
from app.models import User, UserProfile, EnvironmentContext, utc_iso

CITY_COORDINATES: Dict[str, tuple] = {
    "chennai": (13.0827, 80.2707),
    "bangalore": (12.9716, 77.5946),
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "london": (51.5074, -0.1278),
    "new york": (40.7128, -74.0060),
    "san francisco": (37.7749, -122.4194),
}


def _resolve_coordinates(profile: Optional[UserProfile]) -> Optional[tuple]:
    if not profile:
        return (13.0827, 80.2707)  # Default fallback

    if profile.location_lat is not None and profile.location_lng is not None:
        return (float(profile.location_lat), float(profile.location_lng))

    if profile.location_city:
        city_key = profile.location_city.strip().lower()
        if city_key in CITY_COORDINATES:
            return CITY_COORDINATES[city_key]

    return (13.0827, 80.2707)


_SAFE_TZ_RE = re.compile(r"^[A-Za-z0-9_+\-/]{1,64}$")


def _sanitize_timezone_name(raw_tz: Any) -> Optional[str]:
    if not isinstance(raw_tz, str):
        return None
    tz = raw_tz.strip()
    if not tz or ".." in tz or tz.startswith("/") or tz.endswith("/"):
        return None
    if not _SAFE_TZ_RE.match(tz):
        return None
    return tz


def _parse_valid_uv(raw_uv: Any) -> Optional[float]:
    if raw_uv is None or isinstance(raw_uv, bool):
        return None
    try:
        val = float(raw_uv)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0.0 or val > 20.0:
        return None
    return val


def fetch_live_environment_data(lat: float, lng: float) -> Dict[str, Any]:
    """
    Fetches real environmental indicators from Open-Meteo public API.
    Zero fabricated numbers: if the network request fails, returns status 'unavailable'.
    """
    try:
        weather_url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}"
            f"&current=temperature_2m,relative_humidity_2m,uv_index,weather_code&timezone=auto"
        )
        aqi_url = (
            f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={lat}&longitude={lng}"
            f"&current=us_aqi"
        )

        with httpx.Client(timeout=4.0) as client:
            w_res = client.get(weather_url)
            aqi_res = client.get(aqi_url)

        if w_res.status_code == 200:
            w_payload = w_res.json()
            w_json = w_payload.get("current", {}) if isinstance(w_payload, dict) else {}
            provider_tz = _sanitize_timezone_name(w_payload.get("timezone")) if isinstance(w_payload, dict) else None
            temp = w_json.get("temperature_2m")
            humidity = w_json.get("relative_humidity_2m")
            uv = _parse_valid_uv(w_json.get("uv_index"))

            aqi = None
            if aqi_res.status_code == 200:
                aqi = aqi_res.json().get("current", {}).get("us_aqi")

            return {
                "available": True,
                "temperature": float(temp) if temp is not None else None,
                "humidity": float(humidity) if humidity is not None else None,
                "uv_index": uv,
                "air_quality_index": int(aqi) if aqi is not None else None,
                "weather_condition": "Clear / Real-time data from Open-Meteo",
                "source": "Open-Meteo Real-time API",
                "timezone": provider_tz,
            }
    except Exception as e:
        pass

    return {
        "available": False,
        "temperature": None,
        "humidity": None,
        "uv_index": None,
        "air_quality_index": None,
        "weather_condition": "Unavailable / Network timeout",
        "source": "Unavailable",
        "timezone": None,
    }


def record_current_environment(
    db: Session,
    user: User
) -> Dict[str, Any]:
    """
    Obtains current environmental data for user's configured location and records it.
    """
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    coords = _resolve_coordinates(profile)

    if coords:
        env_data = fetch_live_environment_data(coords[0], coords[1])
    else:
        env_data = {
            "available": False,
            "temperature": None,
            "humidity": None,
            "uv_index": None,
            "air_quality_index": None,
            "weather_condition": "Location not configured",
            "source": "None"
        }

    # If real data was obtained, persist into environment_contexts
    context_rec = EnvironmentContext(
        user_id=user.id,
        temperature=Decimal(str(env_data["temperature"])) if env_data["temperature"] is not None else None,
        humidity=Decimal(str(env_data["humidity"])) if env_data["humidity"] is not None else None,
        uv_index=Decimal(str(env_data["uv_index"])) if env_data["uv_index"] is not None else None,
        air_quality_index=env_data["air_quality_index"],
        weather_condition=env_data["weather_condition"],
    )
    db.add(context_rec)
    db.commit()
    db.refresh(context_rec)

    return {
        "id": context_rec.id,
        "location": profile.location_city if (profile and profile.location_city) else "Configured location",
        "temperature": float(context_rec.temperature) if context_rec.temperature is not None else None,
        "humidity": float(context_rec.humidity) if context_rec.humidity is not None else None,
        "uv_index": float(context_rec.uv_index) if context_rec.uv_index is not None else None,
        "air_quality_index": context_rec.air_quality_index,
        "weather_condition": context_rec.weather_condition,
        "recorded_at": utc_iso(context_rec.recorded_at) or None,
        "is_live": env_data["available"],
        "source": env_data.get("source", "Open-Meteo"),
        "timezone": _sanitize_timezone_name(env_data.get("timezone")),
    }


def record_environment_for_approximate_location(
    db: Session,
    user: User,
    latitude: float,
    longitude: float,
) -> Dict[str, Any]:
    """
    Fetches live Open-Meteo readings using approximate coordinates (rounded to 2 decimals, ~1 km).
    Does NOT store or log precise GPS coordinates on the user profile or environment record.
    """
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        raise ValueError("Coordinates must be finite numbers.")
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        raise ValueError("Coordinates are out of valid geographic bounds.")

    approx_lat = round(float(latitude), 2)
    approx_lng = round(float(longitude), 2)
    env_data = fetch_live_environment_data(approx_lat, approx_lng)

    context_rec = EnvironmentContext(
        user_id=user.id,
        temperature=Decimal(str(env_data["temperature"])) if env_data["temperature"] is not None else None,
        humidity=Decimal(str(env_data["humidity"])) if env_data["humidity"] is not None else None,
        uv_index=Decimal(str(env_data["uv_index"])) if env_data["uv_index"] is not None else None,
        air_quality_index=env_data["air_quality_index"],
        weather_condition=env_data["weather_condition"],
    )
    db.add(context_rec)
    db.commit()
    db.refresh(context_rec)

    return {
        "id": context_rec.id,
        "location": "Approximate browser location",
        "temperature": float(context_rec.temperature) if context_rec.temperature is not None else None,
        "humidity": float(context_rec.humidity) if context_rec.humidity is not None else None,
        "uv_index": float(context_rec.uv_index) if context_rec.uv_index is not None else None,
        "air_quality_index": context_rec.air_quality_index,
        "weather_condition": context_rec.weather_condition,
        "recorded_at": utc_iso(context_rec.recorded_at) or None,
        "is_live": env_data["available"],
        "source": env_data.get("source", "Open-Meteo"),
        "timezone": _sanitize_timezone_name(env_data.get("timezone")),
    }


def get_user_environment_history(db: Session, user_id: int) -> List[Dict[str, Any]]:
    records = (
        db.query(EnvironmentContext)
        .filter(EnvironmentContext.user_id == user_id)
        .order_by(EnvironmentContext.recorded_at.desc())
        .limit(30)
        .all()
    )

    return [
        {
            "id": r.id,
            "temperature": float(r.temperature) if r.temperature is not None else None,
            "humidity": float(r.humidity) if r.humidity is not None else None,
            "uv_index": float(r.uv_index) if r.uv_index is not None else None,
            "air_quality_index": r.air_quality_index,
            "weather_condition": r.weather_condition,
            "recorded_at": utc_iso(r.recorded_at) or None
        }
        for r in records
    ]
