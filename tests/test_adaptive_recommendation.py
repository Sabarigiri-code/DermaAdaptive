from datetime import datetime, timezone, timedelta
from decimal import Decimal

from app.models import (
    User, UserProfile, SkinProfile, Product, ProductCategory,
    SkinAnalysis, SkinFeature, EnvironmentContext, UsageLog, Feedback,
    ProgressRecord, Recommendation, RecommendationItem
)
from app.adaptive_engine import (
    WEIGHT_CURRENT_EVIDENCE,
    WEIGHT_HISTORY_EVIDENCE,
    WEIGHT_ENV_EVIDENCE,
    WEIGHT_USAGE_EVIDENCE,
    WEIGHT_FEEDBACK_EVIDENCE,
    HIGH_RELIABILITY_THRESHOLD,
    MEDIUM_RELIABILITY_THRESHOLD,
    MINIMUM_RELIABILITY_THRESHOLD,
    INCONSISTENCY_PENALTY,
    extract_evidence_components,
    calculate_reliability_score,
    evaluate_reliability_gate,
    execute_adaptive_recommendation,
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
# TEST 1: High-quality current + historical evidence -> Strong adaptive recommendation
# --------------------------------------------------------------------------
def test_1_high_reliability_strong_adaptation(client):
    headers = register_and_login(client, "test1_high@test.com", "Password123!", "High Evidence User")
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "test1_high@test.com").first()

    # 1. Set skin profile (sensitive, redness concern)
    client.put("/api/skin-profile", headers=headers, json={
        "self_reported_skin_type": "sensitive",
        "primary_concerns": ["redness"],
        "skin_sensitivity": "high"
    })

    # 2. Add 3 sequential high-quality analyses showing declining trend (redness increasing)
    for i in range(3):
        a = SkinAnalysis(
            user_id=user.id,
            image_file_path=f"uploads/a_{i}.jpg",
            quality_score=94.0,
            detected_skin_type="sensitive",
            notes="redness",
            created_at=datetime.now(timezone.utc) - timedelta(days=20 - (i * 7))
        )
        db.add(a)
        db.commit()
        db.refresh(a)
        # Redness worsening from 0.20 to 0.45
        db.add(SkinFeature(skin_analysis_id=a.id, feature_name="redness", feature_value=0.20 + (i * 0.12), confidence=0.92))
        db.commit()

    # 3. Add rich real environmental context (High UV 7.5, High humidity 80%)
    env = EnvironmentContext(
        user_id=user.id,
        temperature=Decimal("32.5"),
        humidity=Decimal("80.0"),
        uv_index=Decimal("7.5"),
        air_quality_index=45,
        weather_condition="Sunny & Humid",
        recorded_at=datetime.now(timezone.utc)
    )
    db.add(env)

    # 4. Add rich usage logs (15 logs)
    for d in range(15):
        db.add(UsageLog(
            user_id=user.id,
            product_id=1,
            log_date=datetime.now(timezone.utc).date() - timedelta(days=d),
            time_of_day="AM" if d % 2 == 0 else "PM"
        ))

    # 5. Add positive feedback (5 feedbacks)
    for _ in range(5):
        db.add(Feedback(
            user_id=user.id,
            product_id=1,
            rating=5,
            effect_observed="Soothing relief",
            caused_breakout=False
        ))
    db.commit()
    db.close()

    # Execute adaptive recommendation
    res = client.post("/api/recommendations/adaptive", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    # Verify High Reliability & Strong Adaptation Gate
    assert data["reliabilityScore"] >= HIGH_RELIABILITY_THRESHOLD
    assert data["reliabilityLevel"] == "HIGH"
    assert data["adaptationLevel"] == "STRONG_ADAPTATION"
    assert data["adaptationFactor"] == 1.0
    assert data["longitudinalTrend"] == "DECLINING"
    assert data["retainedPrevious"] is False
    assert len(data["finalRecommendation"]["allRankedProducts"]) > 0

    # Verify S_final = S_base + A * Delta across ranked products
    products = data["finalRecommendation"]["allRankedProducts"]
    for p in products:
        assert p["baseScore"] is not None
        assert p["deltaScore"] is not None
        expected_score = max(min(float(p["baseScore"]) + (data["adaptationFactor"] * float(p["deltaScore"])), 100.0), 5.0)
        assert abs(float(p["matchScore"]) - expected_score) <= 0.05

    # Under declining trend and high UV, Cica Barrier Serum and Sunscreen should have adaptive boosts
    cica_serum = next(p for p in products if "cica" in p["product"]["name"].lower())
    assert "Barrier Recovery" in cica_serum["supportingFactors"]


# --------------------------------------------------------------------------
# TEST 2: Moderate evidence -> Moderate adaptation
# --------------------------------------------------------------------------
def test_2_moderate_reliability_adaptation(client):
    headers = register_and_login(client, "test2_mod@test.com", "Password123!", "Mod Evidence User")
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "test2_mod@test.com").first()

    # 2 analyses (initial delta), moderate quality (75), no environment, 4 usage logs, 1 feedback
    for i in range(2):
        a = SkinAnalysis(
            user_id=user.id,
            image_file_path=f"uploads/m_{i}.jpg",
            quality_score=75.0,
            detected_skin_type="normal",
            created_at=datetime.now(timezone.utc) - timedelta(days=10 - (i * 5))
        )
        db.add(a)
        db.commit()
        db.refresh(a)
        db.add(SkinFeature(skin_analysis_id=a.id, feature_name="hydration", feature_value=0.50 + (i * 0.05), confidence=0.80))
        db.commit()

    for d in range(4):
        db.add(UsageLog(
            user_id=user.id,
            product_id=1,
            log_date=datetime.now(timezone.utc).date() - timedelta(days=d),
            time_of_day="AM"
        ))
    db.add(Feedback(user_id=user.id, product_id=1, rating=4))
    db.commit()
    db.close()

    res = client.post("/api/recommendations/adaptive", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    assert MEDIUM_RELIABILITY_THRESHOLD <= data["reliabilityScore"] < HIGH_RELIABILITY_THRESHOLD
    assert data["reliabilityLevel"] == "MEDIUM"
    assert data["adaptationLevel"] == "MODERATE_ADAPTATION"
    assert data["adaptationFactor"] == 0.5

    # Verify S_final = S_base + A * Delta with A = 0.5
    for p in data["finalRecommendation"]["allRankedProducts"]:
        expected_score = max(min(float(p["baseScore"]) + (data["adaptationFactor"] * float(p["deltaScore"])), 100.0), 5.0)
        assert abs(float(p["matchScore"]) - expected_score) <= 0.05


# --------------------------------------------------------------------------
# TEST 3: Low reliability -> Conservative recommendation
# --------------------------------------------------------------------------
def test_3_low_reliability_conservative_adaptation(client):
    headers = register_and_login(client, "test3_low@test.com", "Password123!", "Low Evidence User")
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "test3_low@test.com").first()

    # Single analysis with moderate quality (72.0), confidence (0.85), no logs, no environment, no feedback
    a = SkinAnalysis(
        user_id=user.id,
        image_file_path="uploads/low.jpg",
        quality_score=72.0,
        detected_skin_type="combination",
        created_at=datetime.now(timezone.utc)
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    db.add(SkinFeature(skin_analysis_id=a.id, feature_name="oiliness", feature_value=0.65, confidence=0.85))
    db.commit()
    db.close()

    res = client.post("/api/recommendations/adaptive", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    assert MINIMUM_RELIABILITY_THRESHOLD <= data["reliabilityScore"] < MEDIUM_RELIABILITY_THRESHOLD
    assert data["reliabilityLevel"] == "LOW"
    assert data["adaptationLevel"] == "CONSERVATIVE_ADAPTATION"
    assert data["adaptationFactor"] == 0.2

    # Verify S_final = S_base + A * Delta with A = 0.2
    for p in data["finalRecommendation"]["allRankedProducts"]:
        expected_score = max(min(float(p["baseScore"]) + (data["adaptationFactor"] * float(p["deltaScore"])), 100.0), 5.0)
        assert abs(float(p["matchScore"]) - expected_score) <= 0.05


# --------------------------------------------------------------------------
# TEST 4: Insufficient historical data -> Insufficient-data handling
# --------------------------------------------------------------------------
def test_4_insufficient_historical_data_handling(client):
    headers = register_and_login(client, "test4_nodata@test.com", "Password123!", "No Data User")

    # Brand new user: 0 analyses, 0 logs, 0 feedback
    res = client.post("/api/recommendations/adaptive", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    assert data["longitudinalTrend"] == "INSUFFICIENT_DATA"
    assert data["reliabilityScore"] < MINIMUM_RELIABILITY_THRESHOLD
    assert data["reliabilityLevel"] == "INSUFFICIENT"
    assert data["adaptationLevel"] in ("INSUFFICIENT_EVIDENCE", "RETAIN_PREVIOUS")
    assert data["adaptationFactor"] == 0.0
    assert data["evidenceBreakdown"]["historyEvidence"] == 0.0


# --------------------------------------------------------------------------
# TEST 5: Missing environmental data -> Reliability appropriately reduced
# --------------------------------------------------------------------------
def test_5_missing_environmental_data_reduces_reliability(client):
    headers_with_env = register_and_login(client, "test5_env@test.com", "Password123!", "Env User")
    headers_no_env = register_and_login(client, "test5_noenv@test.com", "Password123!", "No Env User")

    db = TestingSessionLocal()
    u_env = db.query(User).filter(User.email == "test5_env@test.com").first()
    u_noenv = db.query(User).filter(User.email == "test5_noenv@test.com").first()

    # Give identical baseline analysis (quality 85) to both
    for u in (u_env, u_noenv):
        a = SkinAnalysis(
            user_id=u.id,
            image_file_path="uploads/test.jpg",
            quality_score=85.0,
            detected_skin_type="normal",
            created_at=datetime.now(timezone.utc)
        )
        db.add(a)
        db.commit()
        db.refresh(a)
        db.add(SkinFeature(skin_analysis_id=a.id, feature_name="hydration", feature_value=0.50, confidence=0.85))
        db.commit()

    # Only u_env receives environment context
    db.add(EnvironmentContext(
        user_id=u_env.id,
        temperature=Decimal("28.0"),
        humidity=Decimal("60.0"),
        uv_index=Decimal("5.0"),
        air_quality_index=50,
        recorded_at=datetime.now(timezone.utc)
    ))
    db.commit()
    db.close()

    res_with_env = client.post("/api/recommendations/adaptive", headers=headers_with_env).json()["data"]
    res_no_env = client.post("/api/recommendations/adaptive", headers=headers_no_env).json()["data"]

    # Reliability without environment context must be strictly lower
    assert res_with_env["reliabilityScore"] > res_no_env["reliabilityScore"]
    assert res_with_env["evidenceBreakdown"]["envEvidence"] == 1.00
    assert res_no_env["evidenceBreakdown"]["envEvidence"] == 0.00
    diff = round(res_with_env["reliabilityScore"] - res_no_env["reliabilityScore"], 4)
    # Difference corresponds to WEIGHT_ENV_EVIDENCE (0.15)
    assert abs(diff - WEIGHT_ENV_EVIDENCE) <= 0.02


# --------------------------------------------------------------------------
# TEST 6: Conflicting/inconsistent evidence -> Conservative behavior
# --------------------------------------------------------------------------
def test_6_conflicting_evidence_inconsistency_penalty(client):
    headers = register_and_login(client, "test6_conflict@test.com", "Password123!", "Conflict User")
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "test6_conflict@test.com").first()

    # Analyses showing "improved" skin
    a1 = SkinAnalysis(user_id=user.id, quality_score=90.0, created_at=datetime.now(timezone.utc) - timedelta(days=10))
    a2 = SkinAnalysis(user_id=user.id, quality_score=92.0, created_at=datetime.now(timezone.utc))
    db.add_all([a1, a2])
    db.commit()
    db.refresh(a1)
    db.refresh(a2)

    db.add(SkinFeature(skin_analysis_id=a1.id, feature_name="redness", feature_value=0.40, confidence=0.9))
    db.add(SkinFeature(skin_analysis_id=a2.id, feature_name="redness", feature_value=0.25, confidence=0.9))
    db.commit()

    # Progress record marked "improved"
    prog = ProgressRecord(
        user_id=user.id,
        previous_analysis_id=a1.id,
        current_analysis_id=a2.id,
        feature_deltas_json="[]",
        overall_progress_status="improved"
    )
    db.add(prog)

    # But user reported severe breakout/irritation (contradiction)
    db.add(Feedback(
        user_id=user.id,
        product_id=1,
        rating=1,
        effect_observed="breakout",
        caused_breakout=True,
        comments="Severe redness and breakouts"
    ))
    db.commit()
    db.close()

    res = client.post("/api/recommendations/adaptive", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]

    # Inconsistency flag must be True
    assert data["evidenceBreakdown"]["isContradictory"] is True
    # Product that caused breakout must be strictly excluded from recommendation
    products = data["finalRecommendation"]["allRankedProducts"]
    assert not any(p["product"]["id"] == 1 for p in products)


# --------------------------------------------------------------------------
# TEST 7: Existing recommendation and history functionality still works
# --------------------------------------------------------------------------
def test_7_existing_recommendation_and_history_preserved(client):
    headers = register_and_login(client, "test7_existing@test.com", "Password123!", "Existing User")

    # 1. Standard recommendation generate still operates
    gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
    assert gen_res.status_code in (200, 201)
    gen_data = gen_res.json()["data"]
    assert "allRankedProducts" in gen_data
    assert len(gen_data["allRankedProducts"]) > 0

    # 2. Recommendation history still operates
    hist_res = client.get("/api/recommendations/history", headers=headers)
    assert hist_res.status_code == 200
    hist = hist_res.json()["data"]
    assert len(hist) >= 1
    assert hist[0]["id"] == gen_data["id"]

    # 3. Adaptive recommendation executes when evidence is insufficient -> Retains previous
    adapt_res = client.post("/api/recommendations/adaptive", headers=headers)
    assert adapt_res.status_code == 200
    adapt_data = adapt_res.json()["data"]
    assert adapt_data["retainedPrevious"] is True
    assert adapt_data["adaptationLevel"] == "RETAIN_PREVIOUS"
    assert adapt_data["adaptationFactor"] == 0.0

    # 4. Now add an analysis and re-run adaptive -> Generates new recommendation
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "test7_existing@test.com").first()
    a = SkinAnalysis(user_id=user.id, quality_score=85.0, detected_skin_type="normal", created_at=datetime.now(timezone.utc))
    db.add(a)
    db.commit()
    db.refresh(a)
    db.add(SkinFeature(skin_analysis_id=a.id, feature_name="hydration", feature_value=0.50, confidence=0.88))
    db.commit()
    db.close()

    adapt_res_2 = client.post("/api/recommendations/adaptive", headers=headers)
    assert adapt_res_2.status_code == 200
    adapt_data_2 = adapt_res_2.json()["data"]
    assert adapt_data_2["retainedPrevious"] is False
    assert adapt_data_2["adaptationFactor"] > 0.0

    # 5. History now contains both original and newly generated recommendation
    hist_res_2 = client.get("/api/recommendations/history", headers=headers)
    assert hist_res_2.status_code == 200
    assert len(hist_res_2.json()["data"]) >= 2


# --------------------------------------------------------------------------
# TEST 8: Feedback Ordering Regression Tests
# --------------------------------------------------------------------------
def test_8_feedback_ordering_contradiction_regression(client):
    """
    Verifies that contradiction detection:
    1. Ignores older breakout records outside the latest 3.
    2. Detects a breakout within the latest 3.
    3. Calculates average rating strictly from the latest 3 records regardless of insertion order.
    """
    db = TestingSessionLocal()
    # Create isolated user for this test
    user = User(
        email="test8_fb_order@test.com",
        password_hash="fakehash",
        full_name="FB Ordering Tester",
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    now = datetime.now(timezone.utc)

    # Add 2 analyses so analysis_count >= 2
    for i in range(2):
        a = SkinAnalysis(
            user_id=user.id,
            quality_score=90.0,
            detected_skin_type="normal",
            created_at=now - timedelta(days=10 - i * 5)
        )
        db.add(a)
    db.commit()

    # Create progress record indicating 'improved'
    prog = ProgressRecord(
        user_id=user.id,
        previous_analysis_id=1,
        current_analysis_id=2,
        feature_deltas_json="{}",
        overall_progress_status="improved",
        recorded_at=now
    )
    db.add(prog)

    # 1. Add 1 old breakout record (date = 10 days ago) and 3 newer safe records (date = 3, 2, 1 days ago)
    # The old breakout is NOT in the latest 3!
    old_breakout = Feedback(
        user_id=user.id,
        product_id=1,
        rating=2,
        caused_breakout=True,
        feedback_date=now - timedelta(days=10)
    )
    safe_1 = Feedback(
        user_id=user.id,
        product_id=1,
        rating=4,
        caused_breakout=False,
        feedback_date=now - timedelta(days=3)
    )
    safe_2 = Feedback(
        user_id=user.id,
        product_id=1,
        rating=4,
        caused_breakout=False,
        feedback_date=now - timedelta(days=2)
    )
    safe_3 = Feedback(
        user_id=user.id,
        product_id=1,
        rating=4,
        caused_breakout=False,
        feedback_date=now - timedelta(days=1)
    )

    db.add_all([old_breakout, safe_1, safe_2, safe_3])
    db.commit()

    # Evidence extraction should NOT be contradictory because latest 3 are all safe_1, safe_2, safe_3
    evidence, meta, is_contra = extract_evidence_components(db, user, None, None)
    assert meta["feedback_count"] == 4
    assert is_contra is False

    # 2. Now add a new breakout (date = now) -> latest 3 becomes [new_breakout, safe_3, safe_2]
    new_breakout = Feedback(
        user_id=user.id,
        product_id=1,
        rating=1,
        caused_breakout=True,
        feedback_date=now
    )
    db.add(new_breakout)
    db.commit()

    evidence, meta, is_contra = extract_evidence_components(db, user, None, None)
    assert is_contra is True, "Recent breakout in top 3 should trigger contradiction"

    # 3. Test rating contradiction with out-of-order insertion
    # Change progress status to 'needs_adjustment'
    prog.overall_progress_status = "needs_adjustment"
    db.commit()

    # Clear old feedbacks for user to test rating logic cleanly
    db.query(Feedback).filter(Feedback.user_id == user.id).delete(synchronize_session='fetch')
    db.commit()

    # Insert out-of-order:
    # Record A: inserted first, but dated oldest (5 days ago), rating = 5.0 (out of window)
    # Record B: inserted second, dated 1 day ago, rating = 2.0
    # Record C: inserted third, dated 2 days ago, rating = 2.0
    # Record D: inserted fourth, dated 3 days ago, rating = 2.0
    # Latest 3 by feedback_date are B, C, D (ratings 2.0, 2.0, 2.0 -> avg 2.0 < 4.8 => NO contradiction)
    # If un-ordered or ordered incorrectly by insertion, Record A (5.0) might leak in.
    rec_a = Feedback(user_id=user.id, product_id=1, rating=5, caused_breakout=False, feedback_date=now - timedelta(days=5))
    rec_b = Feedback(user_id=user.id, product_id=1, rating=2, caused_breakout=False, feedback_date=now - timedelta(days=1))
    rec_c = Feedback(user_id=user.id, product_id=1, rating=2, caused_breakout=False, feedback_date=now - timedelta(days=2))
    rec_d = Feedback(user_id=user.id, product_id=1, rating=2, caused_breakout=False, feedback_date=now - timedelta(days=3))
    db.add_all([rec_a, rec_b, rec_c, rec_d])
    db.commit()

    evidence, meta, is_contra = extract_evidence_components(db, user, None, None)
    assert is_contra is False, "Avg rating of latest 3 is 2.0, should not be contradictory"

    # Now add high rating to latest 3 (make latest all 5.0)
    rec_e = Feedback(user_id=user.id, product_id=1, rating=5, caused_breakout=False, feedback_date=now + timedelta(minutes=1))
    rec_f = Feedback(user_id=user.id, product_id=1, rating=5, caused_breakout=False, feedback_date=now + timedelta(minutes=2))
    rec_g = Feedback(user_id=user.id, product_id=1, rating=5, caused_breakout=False, feedback_date=now + timedelta(minutes=3))
    db.add_all([rec_e, rec_f, rec_g])
    db.commit()

    # Latest 3 are now rec_g, rec_f, rec_e -> avg rating 5.0 >= 4.8 with needs_adjustment -> Contradictory!
    evidence, meta, is_contra = extract_evidence_components(db, user, None, None)
    assert is_contra is True, "Avg rating 5.0 on needs_adjustment progress must trigger contradiction"

    db.close()


# --------------------------------------------------------------------------
# TEST 9: Zero-Confidence Handling Regression Tests
# --------------------------------------------------------------------------
def test_9_zero_confidence_handling_regression():
    """
    Verifies that extract_evidence_components():
    1. Includes feature confidence 0.0 in the mean instead of ignoring it.
    2. Correctly averages a mixture of 0.0 and positive confidence values.
    3. Uses the conservative 0.35 fallback when no features or all-null confidence values exist.
    4. Preserves correct calculation when all features have positive confidence values.
    """
    db = TestingSessionLocal()
    user = User(
        email="test9_conf@test.com",
        password_hash="fakehash",
        full_name="Confidence Tester",
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # 1. Feature with confidence 0.0 only:
    # Quality = 80.0 (norm_quality = 0.8), conf = [0.0] -> mean_conf = 0.0
    # e_current = round(0.5 * 0.8 + 0.5 * 0.0, 4) = 0.40
    a1 = SkinAnalysis(user_id=user.id, quality_score=80.0, detected_skin_type="normal")
    db.add(a1)
    db.commit()
    db.refresh(a1)
    db.add(SkinFeature(skin_analysis_id=a1.id, feature_name="redness", feature_value=0.5, confidence=0.0))
    db.commit()

    ev1, _, _ = extract_evidence_components(db, user, a1, None)
    assert ev1["current_evidence"] == 0.40, f"Expected 0.40 for 0.0 confidence, got {ev1['current_evidence']}"

    # 2. Mixture of 0.0 and positive confidence (0.0 and 0.8):
    # Quality = 100.0 (norm_quality = 1.0), conf = [0.0, 0.8] -> mean_conf = 0.4
    # e_current = round(0.5 * 1.0 + 0.5 * 0.4, 4) = 0.70
    a2 = SkinAnalysis(user_id=user.id, quality_score=100.0, detected_skin_type="normal")
    db.add(a2)
    db.commit()
    db.refresh(a2)
    db.add(SkinFeature(skin_analysis_id=a2.id, feature_name="redness", feature_value=0.5, confidence=0.0))
    db.add(SkinFeature(skin_analysis_id=a2.id, feature_name="hydration", feature_value=0.6, confidence=0.8))
    db.commit()

    ev2, _, _ = extract_evidence_components(db, user, a2, None)
    assert ev2["current_evidence"] == 0.70, f"Expected 0.70 for mixed confidence, got {ev2['current_evidence']}"

    # 3. No features present:
    # Quality = 80.0 (norm_quality = 0.8), no features -> mean_conf fallback = 0.35
    # e_current = round(0.5 * 0.8 + 0.5 * 0.35, 4) = 0.575
    a3 = SkinAnalysis(user_id=user.id, quality_score=80.0, detected_skin_type="normal")
    db.add(a3)
    db.commit()
    db.refresh(a3)

    ev3, _, _ = extract_evidence_components(db, user, a3, None)
    assert ev3["current_evidence"] == 0.575, f"Expected 0.575 for empty feature fallback, got {ev3['current_evidence']}"

    # 4. Features present in analysis object but with None confidence (unpersisted in-memory instance):
    # Quality = 80.0 (norm_quality = 0.8), confidence=None -> mean_conf fallback = 0.35
    # e_current = round(0.5 * 0.8 + 0.5 * 0.35, 4) = 0.575
    a4 = SkinAnalysis(user_id=user.id, quality_score=80.0, detected_skin_type="normal")
    f_none = SkinFeature(feature_name="redness", feature_value=0.5, confidence=None)
    a4.features.append(f_none)

    ev4, _, _ = extract_evidence_components(db, user, a4, None)
    assert ev4["current_evidence"] == 0.575, f"Expected 0.575 for null confidence fallback, got {ev4['current_evidence']}"

    # 5. Standard positive confidence values remain unchanged:
    # Quality = 90.0 (norm_quality = 0.9), conf = [0.80, 0.90] -> mean_conf = 0.85
    # e_current = round(0.5 * 0.9 + 0.5 * 0.85, 4) = 0.875
    a5 = SkinAnalysis(user_id=user.id, quality_score=90.0, detected_skin_type="normal")
    db.add(a5)
    db.commit()
    db.refresh(a5)
    db.add(SkinFeature(skin_analysis_id=a5.id, feature_name="redness", feature_value=0.5, confidence=0.80))
    db.add(SkinFeature(skin_analysis_id=a5.id, feature_name="hydration", feature_value=0.6, confidence=0.90))
    db.commit()

    ev5, _, _ = extract_evidence_components(db, user, a5, None)
    assert ev5["current_evidence"] == 0.875, f"Expected 0.875 for positive confidence values, got {ev5['current_evidence']}"

    db.close()
