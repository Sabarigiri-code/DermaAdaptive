from datetime import datetime, timezone
from unittest.mock import patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.auth import SESSION_COOKIE_NAME
from app.main import app
from app.models import SkinAnalysis, User
from tests.conftest import TestingSessionLocal


def _dummy_png_bytes() -> bytes:
    img = np.full((120, 120, 3), 120, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _register_user(email: str, password: str, full_name: str):
    client = TestClient(app)
    res = client.post("/api/auth/register", json={
        "email": email,
        "password": password,
        "full_name": full_name,
    })
    assert res.status_code in (200, 201), res.text
    body = res.json()
    token = body.get("access_token") or body.get("token")
    session_cookie = res.cookies.get(SESSION_COOKIE_NAME)
    assert token
    assert session_cookie
    return token, session_cookie, body["user"]["id"]


def test_cv_endpoints_reject_anonymous_invalid_and_inactive():
    png = _dummy_png_bytes()

    # 1. Anonymous requests (no Bearer token, no session cookie)
    anon_client = TestClient(app)
    qc_anon = anon_client.post(
        "/api/quality-check",
        files={"file": ("face.png", png, "image/png")},
    )
    assert qc_anon.status_code == 401

    af_anon = anon_client.post(
        "/api/analyze-face",
        files={"file": ("face.png", png, "image/png")},
    )
    assert af_anon.status_code == 401

    # 2. Invalid Bearer token
    bad_bearer_headers = {"Authorization": "Bearer not.a.valid.jwt"}
    assert anon_client.post(
        "/api/quality-check",
        headers=bad_bearer_headers,
        files={"file": ("face.png", png, "image/png")},
    ).status_code == 401
    assert anon_client.post(
        "/api/analyze-face",
        headers=bad_bearer_headers,
        files={"file": ("face.png", png, "image/png")},
    ).status_code == 401

    # 3. Invalid session cookie
    bad_cookie_client = TestClient(app)
    bad_cookie_client.cookies.set(SESSION_COOKIE_NAME, "invalid.cookie.token")
    assert bad_cookie_client.post(
        "/api/quality-check",
        files={"file": ("face.png", png, "image/png")},
    ).status_code == 401
    assert bad_cookie_client.post(
        "/api/analyze-face",
        files={"file": ("face.png", png, "image/png")},
    ).status_code == 401

    # 4. Deactivated user -> 403 on both endpoints
    inactive_token, inactive_cookie, inactive_id = _register_user(
        "cv_inactive@test.com", "Password123!", "Inactive CV User"
    )
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.id == inactive_id).first()
        user.is_active = False
        db.commit()
    finally:
        db.close()

    bearer_client = TestClient(app)
    assert bearer_client.post(
        "/api/quality-check",
        headers={"Authorization": f"Bearer {inactive_token}"},
        files={"file": ("face.png", png, "image/png")},
    ).status_code == 403

    cookie_client = TestClient(app)
    cookie_client.cookies.set(SESSION_COOKIE_NAME, inactive_cookie)
    assert cookie_client.post(
        "/api/analyze-face",
        files={"file": ("face.png", png, "image/png")},
    ).status_code == 403


def test_quality_check_accepts_bearer_and_session_cookie():
    png = _dummy_png_bytes()
    token, session_cookie, _ = _register_user(
        "cv_qc_user@test.com", "Password123!", "QC User"
    )

    # Bearer token flow (fresh client with no cookies)
    bearer_client = TestClient(app)
    res_bearer = bearer_client.post(
        "/api/quality-check",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("face.png", png, "image/png")},
    )
    assert res_bearer.status_code == 200, res_bearer.text
    body_b = res_bearer.json()
    assert "is_valid" in body_b
    assert "blur_score" in body_b
    assert "brightness_score" in body_b
    assert "face_detected" in body_b

    # HttpOnly session cookie flow (no Authorization header)
    cookie_client = TestClient(app)
    cookie_client.cookies.set(SESSION_COOKIE_NAME, session_cookie)
    res_cookie = cookie_client.post(
        "/api/quality-check",
        files={"file": ("face.png", png, "image/png")},
    )
    assert res_cookie.status_code == 200, res_cookie.text
    body_c = res_cookie.json()
    assert "is_valid" in body_c
    assert "face_detected" in body_c


def test_analyze_face_associates_with_authenticated_user_only():
    png = _dummy_png_bytes()
    token_a, cookie_a, user_a_id = _register_user(
        "cv_user_a@test.com", "Password123!", "CV User A"
    )
    token_b, _, user_b_id = _register_user(
        "cv_user_b@test.com", "Password123!", "CV User B"
    )

    fake_result = {
        "success": True,
        "image_quality_score": 88.5,
        "skin_type": "normal",
        "features": [
            {"feature_name": "oiliness", "value": 0.30, "confidence": 0.85},
            {"feature_name": "hydration", "value": 0.65, "confidence": 0.80},
            {"feature_name": "redness", "value": 0.25, "confidence": 0.88},
            {"feature_name": "texture", "value": 0.20, "confidence": 0.82},
        ],
        "detected_concerns": [],
        "model_version": "v1.0.0-classical-cv",
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
        "message": "Skin analysis completed successfully.",
    }

    with patch("app.api.analyze_skin_features", return_value=fake_result):
        # 1. Authenticated via Bearer token only, trying to spoof user_id of User B
        bearer_client = TestClient(app)
        res_bearer = bearer_client.post(
            f"/api/analyze-face?user_id={user_b_id}",
            headers={"Authorization": f"Bearer {token_a}"},
            data={"user_id": str(user_b_id)},
            files={"file": ("face.png", png, "image/png")},
        )
        assert res_bearer.status_code == 200, res_bearer.text
        assert res_bearer.json()["success"] is True

        # 2. Authenticated via HttpOnly session cookie only (no Bearer header), trying to spoof User B
        cookie_client = TestClient(app)
        cookie_client.cookies.set(SESSION_COOKIE_NAME, cookie_a)
        res_cookie = cookie_client.post(
            f"/api/analyze-face?user_id={user_b_id}",
            data={"user_id": str(user_b_id)},
            files={"file": ("face.png", png, "image/png")},
        )
        assert res_cookie.status_code == 200, res_cookie.text
        assert res_cookie.json()["success"] is True

    # Verify DB rows strictly belong to User A (and 0 belong to User B)
    db = TestingSessionLocal()
    try:
        a_rows = (
            db.query(SkinAnalysis)
            .filter(SkinAnalysis.user_id == user_a_id)
            .order_by(SkinAnalysis.id.asc())
            .all()
        )
        b_rows = db.query(SkinAnalysis).filter(SkinAnalysis.user_id == user_b_id).all()
        assert len(a_rows) == 2
        assert a_rows[0].is_follow_up is False
        assert a_rows[1].is_follow_up is True
        assert len(b_rows) == 0
    finally:
        db.close()

    # Verify API history isolation matches DB ownership
    hist_a = TestClient(app).get(
        "/api/analyses/history",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    hist_b = TestClient(app).get(
        "/api/analyses/history",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert hist_a.status_code == 200 and len(hist_a.json()["data"]) == 2
    assert hist_b.status_code == 200 and len(hist_b.json()["data"]) == 0
