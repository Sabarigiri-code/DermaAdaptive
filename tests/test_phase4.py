from datetime import datetime, timezone, timedelta
from app.models import (
    User, UserProfile, SkinProfile, Product, ProductCategory,
    SkinAnalysis, SkinFeature, EnvironmentContext, Routine, RoutineItem,
    UsageLog, Feedback, ProgressRecord
)
from tests.conftest import TestingSessionLocal


def register_and_login(client, email, password, name):
    reg_resp = client.post("/api/auth/register", json={
        "email": email,
        "password": password,
        "full_name": name
    })
    assert reg_resp.status_code in (200, 201), reg_resp.text

    login_resp = client.post("/api/auth/login", json={
        "email": email,
        "password": password
    })
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json().get("access_token") or login_resp.json().get("token")
    return {"Authorization": f"Bearer {token}"}


# --------------------------------------------------------------------------
# 1. Test analysis history belongs to correct user
# --------------------------------------------------------------------------
def test_1_analysis_history_belongs_to_correct_user(client):
    headers = register_and_login(client, "test1_user@test.com", "Password123!", "Test One")
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "test1_user@test.com").first()

    analysis = SkinAnalysis(
        user_id=user.id,
        image_file_path="uploads/test1.jpg",
        quality_score=90.0,
        detected_skin_type="dry",
        notes="dryness",
        created_at=datetime.now(timezone.utc)
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    a_id = analysis.id

    feat = SkinFeature(
        skin_analysis_id=analysis.id,
        feature_name="hydration",
        feature_value=0.4200,
        confidence=0.8800
    )
    db.add(feat)
    db.commit()
    db.close()

    res = client.get("/api/analyses/history", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert len(data) >= 1
    assert data[0]["id"] == a_id


# --------------------------------------------------------------------------
# 2. Test another user cannot access analysis history
# --------------------------------------------------------------------------
def test_2_another_user_cannot_access_analysis_history(client):
    headers_owner = register_and_login(client, "owner@test.com", "Password123!", "Owner")
    headers_intruder = register_and_login(client, "intruder@test.com", "Password123!", "Intruder")

    db = TestingSessionLocal()
    owner = db.query(User).filter(User.email == "owner@test.com").first()
    analysis = SkinAnalysis(
        user_id=owner.id,
        image_file_path="uploads/owner.jpg",
        quality_score=95.0,
        detected_skin_type="normal",
        created_at=datetime.now(timezone.utc)
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    a_id = analysis.id
    db.close()

    # Intruder's history must NOT contain owner's analysis
    res_list = client.get("/api/analyses/history", headers=headers_intruder)
    assert res_list.status_code == 200
    assert len(res_list.json()["data"]) == 0

    # Intruder directly requesting owner's analysis by ID must be rejected
    res_single = client.get(f"/api/analyses/{a_id}", headers=headers_intruder)
    assert res_single.status_code in (403, 404)


# --------------------------------------------------------------------------
# 3. Test baseline is selected correctly
# --------------------------------------------------------------------------
def test_3_baseline_is_selected_correctly(client):
    headers = register_and_login(client, "baseline_test@test.com", "Password123!", "Baseline User")
    db = TestingSessionLocal()
    u = db.query(User).filter(User.email == "baseline_test@test.com").first()

    # Create baseline analysis
    a_base = SkinAnalysis(
        user_id=u.id,
        image_file_path="uploads/base.jpg",
        quality_score=85.0,
        detected_skin_type="oily",
        created_at=datetime.now(timezone.utc) - timedelta(days=20)
    )
    db.add(a_base)
    db.commit()
    db.refresh(a_base)
    base_id = a_base.id

    feat1 = SkinFeature(skin_analysis_id=base_id, feature_name="oiliness", feature_value=0.7000, confidence=0.85)
    db.add(feat1)
    db.commit()
    db.close()

    res = client.get("/api/progress", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["hasData"] is True
    assert data["analysisCount"] == 1
    assert data["baselineAnalysisId"] == base_id
    assert data["overallStatus"] == "baseline_established"


# --------------------------------------------------------------------------
# 4. Test current vs baseline delta is correct
# --------------------------------------------------------------------------
def test_4_current_vs_baseline_delta_is_correct(client):
    headers = register_and_login(client, "delta_test@test.com", "Password123!", "Delta User")
    db = TestingSessionLocal()
    u = db.query(User).filter(User.email == "delta_test@test.com").first()

    a1 = SkinAnalysis(
        user_id=u.id,
        image_file_path="uploads/d1.jpg",
        quality_score=85.0,
        detected_skin_type="sensitive",
        created_at=datetime.now(timezone.utc) - timedelta(days=10)
    )
    db.add(a1)
    db.commit()
    db.refresh(a1)
    a1_id = a1.id

    db.add(SkinFeature(skin_analysis_id=a1_id, feature_name="redness", feature_value=0.5000, confidence=0.9))
    db.commit()

    a2 = SkinAnalysis(
        user_id=u.id,
        image_file_path="uploads/d2.jpg",
        quality_score=89.0,
        detected_skin_type="sensitive",
        is_follow_up=True,
        created_at=datetime.now(timezone.utc)
    )
    db.add(a2)
    db.commit()
    db.refresh(a2)
    a2_id = a2.id

    db.add(SkinFeature(skin_analysis_id=a2_id, feature_name="redness", feature_value=0.3500, confidence=0.92))
    db.commit()
    db.close()

    res = client.get("/api/progress", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["analysisCount"] == 2
    delta_item = [d for d in data["deltas"] if d["featureName"] == "redness"][0]
    assert delta_item["baselineValue"] == 0.5000
    assert delta_item["currentValue"] == 0.3500
    assert delta_item["delta"] == -0.1500
    assert delta_item["direction"] == "decreased"


# --------------------------------------------------------------------------
# 5. Test progress endpoint works
# --------------------------------------------------------------------------
def test_5_progress_endpoint_works(client):
    headers = register_and_login(client, "prog_api@test.com", "Password123!", "Prog User")
    res = client.get("/api/progress", headers=headers)
    assert res.status_code == 200
    assert res.json()["success"] is True


# --------------------------------------------------------------------------
# 6. Test environment storage/retrieval works when data is available
# --------------------------------------------------------------------------
def test_6_environment_storage_retrieval_works(client):
    headers = register_and_login(client, "env_user@test.com", "Password123!", "Env User")

    client.put("/api/profile", headers=headers, json={
        "location_city": "Mumbai",
        "location_lat": 19.0760,
        "location_lng": 72.8777
    })

    cur_res = client.get("/api/environment/current", headers=headers)
    assert cur_res.status_code == 200
    env_data = cur_res.json()["data"]
    assert "temperature" in env_data

    hist_res = client.get("/api/environment/history", headers=headers)
    assert hist_res.status_code == 200
    hist = hist_res.json()["data"]
    assert len(hist) >= 1


# --------------------------------------------------------------------------
# 7. Test usage log creation works
# --------------------------------------------------------------------------
def test_7_usage_log_creation_works(client):
    headers = register_and_login(client, "usage_user@test.com", "Password123!", "Usage User")
    prod = client.get("/api/products", headers=headers).json()["data"][0]

    res = client.post("/api/usage", headers=headers, json={
        "product_id": prod["id"],
        "time_of_day": "PM",
        "notes": "Night routine soothing barrier treatment"
    })
    assert res.status_code == 201
    log = res.json()["data"]
    assert log["productId"] == prod["id"]
    assert log["timeOfDay"] == "PM"


# --------------------------------------------------------------------------
# 8. Test feedback creation works
# --------------------------------------------------------------------------
def test_8_feedback_creation_works(client):
    headers = register_and_login(client, "fb_user@test.com", "Password123!", "FB User")
    prod = client.get("/api/products", headers=headers).json()["data"][0]

    res = client.post("/api/feedback", headers=headers, json={
        "product_id": prod["id"],
        "rating": 4,
        "effect_observed": "Calmed redness after sunburn.",
        "caused_breakout": False,
        "comments": "Non-greasy finish."
    })
    assert res.status_code == 201
    fb = res.json()["data"]
    assert fb["rating"] == 4
    assert fb["causedBreakout"] is False


# --------------------------------------------------------------------------
# 9. Test recommendation history works
# --------------------------------------------------------------------------
def test_9_recommendation_history_works(client):
    headers = register_and_login(client, "rec_hist_user@test.com", "Password123!", "Rec User")

    client.put("/api/skin-profile", headers=headers, json={
        "self_reported_skin_type": "combination",
        "primary_concerns": ["oiliness"],
        "skin_sensitivity": "normal"
    })

    gen = client.post("/api/recommendations/generate", headers=headers, json={})
    assert gen.status_code in (200, 201)

    hist = client.get("/api/recommendations/history", headers=headers)
    assert hist.status_code == 200
    hist_data = hist.json()["data"]
    assert len(hist_data) >= 1
    assert hist_data[0]["id"] == gen.json()["data"]["id"]


# --------------------------------------------------------------------------
# 10. Test another user cannot access someone else's history
# --------------------------------------------------------------------------
def test_10_cross_user_isolation_for_all_history(client):
    headers_u1 = register_and_login(client, "private_u1@test.com", "Password123!", "User 1")
    headers_u2 = register_and_login(client, "private_u2@test.com", "Password123!", "User 2")

    # User 1 logs usage and feedback
    prod = client.get("/api/products", headers=headers_u1).json()["data"][0]
    client.post("/api/usage", headers=headers_u1, json={
        "product_id": prod["id"],
        "time_of_day": "AM",
        "notes": "Secret notes"
    })
    client.post("/api/feedback", headers=headers_u1, json={
        "product_id": prod["id"],
        "rating": 5,
        "comments": "User 1 private feedback"
    })

    # User 2 checks usage and feedback history -> Must be empty
    u2_usage = client.get("/api/usage/history", headers=headers_u2).json()["data"]
    assert len(u2_usage) == 0

    u2_feedback = client.get("/api/feedback/history", headers=headers_u2).json()["data"]
    assert len(u2_feedback) == 0
