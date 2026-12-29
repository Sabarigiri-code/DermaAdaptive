from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models import (
    Recommendation,
    RecommendationItem,
    SkinAnalysis,
    SkinFeature,
    SkinProfile,
)
from tests.conftest import TestingSessionLocal


def _register_and_headers(email: str, password: str, name: str):
    client = TestClient(app)
    res = client.post("/api/auth/register", json={
        "email": email,
        "password": password,
        "full_name": name,
    })
    assert res.status_code in (200, 201), res.text
    body = res.json()
    token = body.get("access_token") or body.get("token")
    return {"Authorization": f"Bearer {token}"}, body["user"]["id"]


def _cleanup_user(db, user_id: int):
    rec_ids = [r.id for r in db.query(Recommendation).filter(Recommendation.user_id == user_id).all()]
    if rec_ids:
        db.query(RecommendationItem).filter(RecommendationItem.recommendation_id.in_(rec_ids)).delete(synchronize_session=False)
        db.query(Recommendation).filter(Recommendation.id.in_(rec_ids)).delete(synchronize_session=False)
    analysis_ids = [a.id for a in db.query(SkinAnalysis).filter(SkinAnalysis.user_id == user_id).all()]
    if analysis_ids:
        db.query(SkinFeature).filter(SkinFeature.skin_analysis_id.in_(analysis_ids)).delete(synchronize_session=False)
        db.query(SkinAnalysis).filter(SkinAnalysis.id.in_(analysis_ids)).delete(synchronize_session=False)
    db.query(SkinProfile).filter(SkinProfile.user_id == user_id).delete(synchronize_session=False)
    db.commit()


def test_new_user_latest_recommendation_does_not_auto_generate(client):
    headers, user_id = _register_and_headers(
        "new_user_no_photo@test.com", "Password123!", "New User No Photo"
    )
    db = TestingSessionLocal()
    try:
        res = client.get("/api/recommendations/latest", headers=headers)
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["success"] is True
        assert body["data"] is None
        assert "upload" in body["message"].lower()
        assert "photo" in body["message"].lower()

        # Must NOT have silently created a generic Recommendation row
        assert db.query(Recommendation).filter(Recommendation.user_id == user_id).count() == 0
    finally:
        _cleanup_user(db, user_id)
        db.close()


def test_recommendations_use_cv_analysis_when_skin_profile_missing(client):
    headers, user_id = _register_and_headers(
        "cv_fallback@test.com", "Password123!", "CV Fallback User"
    )
    db = TestingSessionLocal()
    try:
        analysis = SkinAnalysis(
            user_id=user_id,
            image_file_path="uploads/in-memory",
            quality_score=Decimal("80.00"),
            detected_skin_type="oily",
            model_version="v1.0.0-classical-cv",
            is_follow_up=False,
            notes="enlarged_pores,excess_oil",
        )
        db.add(analysis)
        db.flush()
        db.add(SkinFeature(
            skin_analysis_id=analysis.id,
            feature_name="texture",
            feature_value=Decimal("0.6000"),
            confidence=Decimal("0.8200"),
        ))
        db.commit()

        gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
        assert gen_res.status_code in (200, 201), gen_res.text
        gen_data = gen_res.json()["data"]
        assert gen_data["userSkinType"] == "oily"
        assert set(gen_data["userPrimaryConcerns"]) == {"enlarged_pores", "excess_oil"}

        adap_res = client.post("/api/recommendations/adaptive", headers=headers, json={})
        assert adap_res.status_code in (200, 201), adap_res.text
        adap_rec = adap_res.json()["data"]["finalRecommendation"]
        assert adap_rec["userSkinType"] == "oily"
        assert set(adap_rec["userPrimaryConcerns"]) == {"enlarged_pores", "excess_oil"}

        # Explicit SkinProfile still takes precedence when set
        prof_res = client.put("/api/skin-profile", headers=headers, json={
            "selfReportedSkinType": "dry",
            "sensitivityLevel": "HIGH",
            "primaryConcerns": "redness",
        })
        assert prof_res.status_code == 200, prof_res.text

        gen_res2 = client.post("/api/recommendations/generate", headers=headers, json={})
        assert gen_res2.status_code in (200, 201), gen_res2.text
        gen_data2 = gen_res2.json()["data"]
        assert gen_data2["userSkinType"] == "dry"
        assert gen_data2["userPrimaryConcerns"] == ["redness"]
    finally:
        _cleanup_user(db, user_id)
        db.close()


def test_recommendations_html_gates_new_user_until_photo_analysis():
    html_path = Path(__file__).resolve().parent.parent / "static" / "recommendations.html"
    content = html_path.read_text(encoding="utf-8")
    dashboard_path = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"
    dashboard_html = dashboard_path.read_text(encoding="utf-8")

    assert "/api/analyses/history" in content
    assert "Upload a Facial Photo First" in content
    assert 'href="/dashboard.html#facial-skin-analysis"' in content
    assert 'id="facial-skin-analysis"' in dashboard_html
    assert 'id="btn-choose-photo"' in dashboard_html
    assert "scroll-margin-top: 90px;" in dashboard_html
    assert "runAdaptiveBtn.disabled = !hasPhotoAnalysis" in content
    assert "generateRecBtn.disabled = !hasPhotoAnalysis" in content
    assert "Object.prototype.hasOwnProperty.call(res, 'data')" in content
