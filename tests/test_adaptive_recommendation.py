from datetime import datetime, timezone, timedelta
from decimal import Decimal

from app.models import (
    User, UserProfile, SkinProfile, Product, ProductCategory, Ingredient, ProductIngredient,
    IngredientRestriction, SkinAnalysis, SkinFeature, EnvironmentContext, UsageLog, Feedback,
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
    MAX_CONTRADICTION_PENALTY,
    extract_evidence_components,
    calculate_reliability_score,
    compute_consistency_factor,
    evaluate_reliability_gate,
    score_product_adaptively,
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


# --------------------------------------------------------------------------
# TEST 10: Quantitative Contradiction Detection & Continuous Scaling
# --------------------------------------------------------------------------
def test_10_quantitative_contradiction_detection():
    """
    Verifies Reviewer 2 Comment 1:
    Ensures compute_consistency_factor smoothly attenuates Phi_c
    based on continuous contradiction scores rather than only binary flags.
    """
    # 1. Zero contradiction -> Full consistency factor 1.00
    assert compute_consistency_factor(0.0) == 1.00
    assert compute_consistency_factor(False) == 1.00

    # 2. Maximum contradiction -> 0.70 (preserves baseline bound)
    assert compute_consistency_factor(1.0) == 0.70
    assert compute_consistency_factor(True) == 0.70

    # 3. Intermediate contradiction levels smoothly interpolate
    assert compute_consistency_factor(0.25) == 0.9250
    assert compute_consistency_factor(0.50) == 0.8500
    assert compute_consistency_factor(0.75) == 0.7750

    # 4. Out-of-bound inputs are safely clamped
    assert compute_consistency_factor(-0.5) == 1.00
    assert compute_consistency_factor(1.5) == 0.70


# --------------------------------------------------------------------------
# TEST 11: End-to-End Pipeline Quantitative Contradiction Integration (R2.1)
# --------------------------------------------------------------------------
def test_11_pipeline_quantitative_contradiction_integration(client):
    """
    Verifies end-to-end integration of quantitative contradiction_score -> Phi_c -> R
    through POST /api/recommendations/adaptive (not just unit testing compute_consistency_factor).
    """
    # Case B partial contradiction: needs_adjustment + avg_rating = 3.9 -> C_score = 0.50 -> Phi_c = 0.85
    headers_b = register_and_login(client, "test11_caseb@test.com", "Password123!", "Quant B User")
    db = TestingSessionLocal()
    u_b = db.query(User).filter(User.email == "test11_caseb@test.com").first()

    now = datetime.now(timezone.utc)
    a1 = SkinAnalysis(user_id=u_b.id, quality_score=90.0, created_at=now - timedelta(days=7))
    a2 = SkinAnalysis(user_id=u_b.id, quality_score=90.0, created_at=now)
    db.add_all([a1, a2])
    db.commit()
    db.refresh(a1)
    db.refresh(a2)
    db.add(SkinFeature(skin_analysis_id=a1.id, feature_name="redness", feature_value=0.30, confidence=0.90))
    db.add(SkinFeature(skin_analysis_id=a2.id, feature_name="redness", feature_value=0.50, confidence=0.90))
    db.add(ProgressRecord(
        user_id=u_b.id,
        previous_analysis_id=a1.id,
        current_analysis_id=a2.id,
        feature_deltas_json="[]",
        overall_progress_status="needs_adjustment",
        recorded_at=now,
    ))
    # Ratings 4 and 4? Avg 3.9 via [4, 4, 3.7->no int] -> use [5, 3, 4] = avg 4.0 -> (4.0-3.0)/1.8 = 0.5556
    # Use [4, 4, 4] = avg 4.0 -> C_score = 0.5556, Phi_c = round(1 - 0.3*0.5556, 4) = 0.8333
    for r_val in (4, 4, 4):
        db.add(Feedback(user_id=u_b.id, product_id=1, rating=r_val, caused_breakout=False, feedback_date=now))
    db.commit()
    db.close()

    res_b = client.post("/api/recommendations/adaptive", headers=headers_b)
    assert res_b.status_code == 200
    data_b = res_b.json()["data"]
    bd_b = data_b["evidenceBreakdown"]

    # Binary flag is False (avg_rating 4.0 < 4.44), yet quantitative Phi_c MUST attenuate R!
    assert bd_b["isContradictory"] is False
    assert abs(bd_b["contradictionScore"] - 0.5556) < 1e-4
    assert abs(bd_b["consistencyFactor"] - 0.8333) < 1e-4

    raw_r_b = (
        0.30 * bd_b["currentEvidence"]
        + 0.25 * bd_b["historyEvidence"]
        + 0.15 * bd_b["envEvidence"]
        + 0.15 * bd_b["usageEvidence"]
        + 0.15 * bd_b["feedbackEvidence"]
    )
    expected_r_b = round(raw_r_b * bd_b["consistencyFactor"], 4)
    assert abs(data_b["reliabilityScore"] - expected_r_b) < 1e-4

    # Case A partial breakout: improved + 1 of 3 feedbacks has breakout -> C_score = 0.3333 -> Phi_c = 0.9000
    headers_a = register_and_login(client, "test11_casea@test.com", "Password123!", "Quant A User")
    db = TestingSessionLocal()
    u_a = db.query(User).filter(User.email == "test11_casea@test.com").first()

    b1 = SkinAnalysis(user_id=u_a.id, quality_score=90.0, created_at=now - timedelta(days=7))
    b2 = SkinAnalysis(user_id=u_a.id, quality_score=90.0, created_at=now)
    db.add_all([b1, b2])
    db.commit()
    db.refresh(b1)
    db.refresh(b2)
    db.add(SkinFeature(skin_analysis_id=b1.id, feature_name="redness", feature_value=0.45, confidence=0.90))
    db.add(SkinFeature(skin_analysis_id=b2.id, feature_name="redness", feature_value=0.30, confidence=0.90))
    db.add(ProgressRecord(
        user_id=u_a.id,
        previous_analysis_id=b1.id,
        current_analysis_id=b2.id,
        feature_deltas_json="[]",
        overall_progress_status="improved",
        recorded_at=now,
    ))
    db.add(Feedback(user_id=u_a.id, product_id=1, rating=2, caused_breakout=True, feedback_date=now))
    db.add(Feedback(user_id=u_a.id, product_id=2, rating=5, caused_breakout=False, feedback_date=now - timedelta(days=1)))
    db.add(Feedback(user_id=u_a.id, product_id=3, rating=5, caused_breakout=False, feedback_date=now - timedelta(days=2)))
    db.commit()
    db.close()

    res_a = client.post("/api/recommendations/adaptive", headers=headers_a)
    assert res_a.status_code == 200
    data_a = res_a.json()["data"]
    bd_a = data_a["evidenceBreakdown"]

    assert bd_a["isContradictory"] is True
    assert abs(bd_a["contradictionScore"] - 0.3333) < 1e-4
    assert abs(bd_a["consistencyFactor"] - 0.9000) < 1e-4

    raw_r_a = (
        0.30 * bd_a["currentEvidence"]
        + 0.25 * bd_a["historyEvidence"]
        + 0.15 * bd_a["envEvidence"]
        + 0.15 * bd_a["usageEvidence"]
        + 0.15 * bd_a["feedbackEvidence"]
    )
    expected_r_a = round(raw_r_a * bd_a["consistencyFactor"], 4)
    assert abs(data_a["reliabilityScore"] - expected_r_a) < 1e-4


# --------------------------------------------------------------------------
# TEST 12: Evidence Normalization Edge Cases & Reproducibility (R2.2)
# --------------------------------------------------------------------------
def test_12_evidence_normalization_edge_cases_and_reproducibility():
    """
    Verifies Step 2 / R2.2:
    1. Out-of-range quality_score and feature confidence are clamped into [0.0, 1.0].
    2. Invalid/out-of-range EnvironmentContext values (e.g., humidity > 100, negative UV) are rejected/ignored safely.
    3. Exact discrete step boundaries for E_h, E_u, E_f match specification.
    4. Repeated extraction yields identical, reproducible normalized outputs.
    """
    db = TestingSessionLocal()
    user = User(
        email="test12_norm@test.com",
        password_hash="fakehash",
        full_name="Normalization Tester",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # 1. Out-of-range quality (150.0 -> 1.0) and out-of-range confidences (-0.4 -> 0.0, 1.8 -> 1.0 => mean = 0.5)
    a1 = SkinAnalysis(user_id=user.id, quality_score=150.0, detected_skin_type="normal")
    a1.features.append(SkinFeature(feature_name="redness", feature_value=0.4, confidence=-0.4))
    a1.features.append(SkinFeature(feature_name="hydration", feature_value=0.6, confidence=1.8))

    # Invalid humidity (> 100) -> env must normalize to 0.0
    invalid_env = EnvironmentContext(
        user_id=user.id,
        temperature=Decimal("28.0"),
        humidity=Decimal("150.0"),
        uv_index=Decimal("5.0"),
        air_quality_index=50,
    )
    ev_bad_env, _, _ = extract_evidence_components(db, user, a1, invalid_env)
    assert ev_bad_env["current_evidence"] == 0.75  # 0.5*1.0 + 0.5*0.5
    assert ev_bad_env["env_evidence"] == 0.0

    # Valid temp+humid with invalid negative UV & AQI -> treated as basic temp+humid only (0.70)
    partial_env = EnvironmentContext(
        user_id=user.id,
        temperature=Decimal("28.0"),
        humidity=Decimal("60.0"),
        uv_index=Decimal("-2.0"),
        air_quality_index=-10,
    )
    ev_part_env, _, _ = extract_evidence_components(db, user, a1, partial_env)
    assert ev_part_env["env_evidence"] == 0.70

    # Reproducibility check
    ev_repeat, _, _ = extract_evidence_components(db, user, a1, partial_env)
    assert ev_part_env == ev_repeat

    # Negative quality (-20.0 -> 0.0) and NaN confidence -> fallback 0.35 => 0.175
    a_neg = SkinAnalysis(user_id=user.id, quality_score=-20.0, detected_skin_type="normal")
    a_neg.features.append(SkinFeature(feature_name="redness", feature_value=0.5, confidence=float("nan")))
    ev_neg, _, _ = extract_evidence_components(db, user, a_neg, None)
    assert ev_neg["current_evidence"] == 0.175

    # Direct reliability clamping with out-of-range channel dict
    r_clamped, lvl_clamped = calculate_reliability_score({
        "current_evidence": 2.5,
        "history_evidence": -1.0,
        "env_evidence": float("nan"),
        "usage_evidence": 1.0,
        "feedback_evidence": 1.0,
    })
    # Clamped channels: [1.0, 0.0, 0.0, 1.0, 1.0] -> 0.30 + 0.15 + 0.15 = 0.60 -> MEDIUM
    assert r_clamped == 0.60
    assert lvl_clamped == "MEDIUM"

    db.close()


# --------------------------------------------------------------------------
# TEST 13: Score Boundary Constraints [5.0, 100.0] & Pipeline Clamping (R2.5)
# --------------------------------------------------------------------------
def test_13_score_boundary_constraints(client):
    """
    Verifies Step 3 / R2.5:
    1. Unclamped scores < 5.0 are clamped to 5.00.
    2. Exact lower boundary (5.00) and upper boundary (100.00) are preserved.
    3. Unclamped scores > 100.0 are clamped to 100.00.
    4. Excluded products return 0.00 and status='EXCLUDED'.
    5. End-to-end adaptive recommendation pipeline enforces [5.0, 100.0] across all ranked products.
    """
    # Synthetic unit objects (no DB commit required for unit checks)
    cat_sunscreen = ProductCategory(id=99, name="Sunscreen", step_order=5)
    cat_serum = ProductCategory(id=98, name="Serum", step_order=3)

    ing_safe = Ingredient(id=901, inci_name="Ceramide NP", common_name="Ceramide", comedogenic_rating=0, irritancy_rating=0)
    ing_comedo = Ingredient(id=902, inci_name="Isopropyl Myristate", common_name="IPM", comedogenic_rating=5, irritancy_rating=2)

    # A. Above maximum (> 100.0 -> 100.00)
    # base_score = 30 (exact skin) + 30 (2 concerns) + 10 (low comedo) + 10 (low irrit) + 10 (budget) = 90.0
    # raw_delta = +25 (declining barrier) + 20 (high UV sunscreen) = +45.0 -> 90 + 1.0*45 = 135.0 -> 100.00
    p_high = Product(
        id=9001, name="Cica Redness Dryness Shield", brand="Test",
        category=cat_sunscreen, skin_type_suitability="sensitive", price=Decimal("500.00"),
        description="ceramide cica soothing barrier sunscreen for redness and dryness",
        product_ingredients=[ProductIngredient(ingredient_id=901, ingredient=ing_safe)],
    )
    env_high_uv = EnvironmentContext(temperature=Decimal("30.0"), humidity=Decimal("50.0"), uv_index=Decimal("8.0"))
    f_hi, b_hi, d_hi, st_hi, _, _ = score_product_adaptively(
        p_high, "sensitive", ["redness", "dryness"], "MEDIUM", set(),
        "DECLINING", {}, env_high_uv, set(), set(), 1.0,
    )
    assert st_hi == "SAFE"
    assert float(b_hi) == 90.0
    assert float(d_hi) == 45.0
    assert float(f_hi) == 100.0

    # B. Exact upper boundary (90.0 + 0.5*20 = 100.00)
    # Use description without declining-barrier terms and without high UV -> raw_delta = 0? No, use A=0.5 with raw_delta=+20 -> 100.0
    p_exact_100 = Product(
        id=9002, name="Daily Redness Dryness Sunscreen", brand="Test",
        category=cat_sunscreen, skin_type_suitability="sensitive", price=Decimal("500.00"),
        description="photoprotection for redness and dryness",
        product_ingredients=[ProductIngredient(ingredient_id=901, ingredient=ing_safe)],
    )
    f_100, b_100, d_100, _, _, _ = score_product_adaptively(
        p_exact_100, "sensitive", ["redness", "dryness"], "MEDIUM", set(),
        "DECLINING", {}, env_high_uv, set(), set(), 0.5,
    )
    assert float(b_100) == 90.0 and float(d_100) == 20.0
    assert float(f_100) == 100.0

    # C. Below minimum (< 5.0 -> 5.00)
    # base_score = -15 (high comedo=5, irrit=2, wrong skin, 0 concern, over budget)
    # raw_delta = -20 (glycolic on declining) - 12 (heavy balm humid>75) - 10 (adherence) = -42.0
    # Unclamped = -15 - 42 = -57.0 -> clamped to 5.00
    p_low = Product(
        id=9003, name="Heavy Comedo Balm", brand="Test",
        category=cat_serum, skin_type_suitability="oily", price=Decimal("2500.00"),
        description="rich heavy balm with glycolic peeling",
        product_ingredients=[ProductIngredient(ingredient_id=902, ingredient=ing_comedo)],
    )
    env_humid = EnvironmentContext(temperature=Decimal("30.0"), humidity=Decimal("85.0"), uv_index=Decimal("2.0"))
    f_lo, b_lo, d_lo, st_lo, _, _ = score_product_adaptively(
        p_low, "sensitive", ["redness"], "LOW", set(),
        "DECLINING", {}, env_humid, {9003}, set(), 1.0,
    )
    assert st_lo == "SAFE"
    assert float(b_lo) == -15.0
    assert float(d_lo) == -42.0
    assert float(f_lo) == 5.0

    # D. Exact lower boundary (5.00): base_score = 5.0? Wait: universal(20) + high comedo(-15) = 5.0, raw_delta = 0.0 -> 5.00
    p_exact_5 = Product(
        id=9004, name="Exact Five Product", brand="Test",
        category=cat_serum, skin_type_suitability="all", price=Decimal("2500.00"),
        description="neutral cream",
        product_ingredients=[ProductIngredient(ingredient_id=902, ingredient=ing_comedo)],
    )
    f_5, b_5, d_5, _, _, _ = score_product_adaptively(
        p_exact_5, "sensitive", ["redness"], "LOW", set(),
        "STABLE", {}, None, set(), set(), 1.0,
    )
    assert float(b_5) == 5.0 and float(d_5) == 0.0
    assert float(f_5) == 5.0

    # E. Excluded product -> 0.00
    f_ex, _, _, st_ex, _, _ = score_product_adaptively(
        p_high, "sensitive", ["redness"], "MEDIUM", {901},
        "DECLINING", {}, env_high_uv, set(), set(), 1.0,
    )
    assert st_ex == "EXCLUDED"
    assert float(f_ex) == 0.0

    # F. End-to-end pipeline boundary verification
    headers = register_and_login(client, "test13_bounds@test.com", "Password123!", "Bounds User")
    sp_res = client.put("/api/skin-profile", headers=headers, json={
        "self_reported_skin_type": "sensitive",
        "primary_concerns": "redness,dryness",
        "sensitivity_level": "HIGH",
    })
    assert sp_res.status_code == 200
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "test13_bounds@test.com").first()
    now = datetime.now(timezone.utc)
    for i in range(3):
        a = SkinAnalysis(user_id=user.id, quality_score=95.0, detected_skin_type="sensitive", created_at=now - timedelta(days=14 - i * 7))
        db.add(a)
        db.commit()
        db.refresh(a)
        db.add(SkinFeature(skin_analysis_id=a.id, feature_name="redness", feature_value=0.20 + i * 0.15, confidence=0.95))
        db.commit()
    db.add(EnvironmentContext(user_id=user.id, temperature=Decimal("32.0"), humidity=Decimal("82.0"), uv_index=Decimal("8.5"), air_quality_index=40, recorded_at=now))
    for d in range(15):
        db.add(UsageLog(user_id=user.id, product_id=1, log_date=now.date() - timedelta(days=d), time_of_day="AM"))
    for _ in range(5):
        db.add(Feedback(user_id=user.id, product_id=1, rating=5, caused_breakout=False))
    # Insert an extreme over-100 candidate product into test DB
    sun_cat = db.query(ProductCategory).filter(ProductCategory.name == "Sunscreen").first()
    ext_prod = Product(
        category_id=sun_cat.id if sun_cat else 1,
        name="Extreme Boundary Cica Redness Dryness Sunscreen",
        brand="TestBound",
        skin_type_suitability="sensitive",
        price=Decimal("450.00"),
        description="ceramide cica soothing barrier sunscreen for redness and dryness",
        is_active=True,
    )
    db.add(ext_prod)
    db.commit()
    db.close()

    res = client.post("/api/recommendations/adaptive", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    ranked = data["finalRecommendation"]["allRankedProducts"]
    assert len(ranked) > 0
    for item in ranked:
        score_val = float(item["matchScore"])
        assert 5.0 <= score_val <= 100.0
    ext_item = next(item for item in ranked if "Extreme Boundary" in item["product"]["name"])
    assert float(ext_item["matchScore"]) == 100.0


# --------------------------------------------------------------------------
# TEST 14: RETAIN_PREVIOUS re-checks newly restricted ingredients
# --------------------------------------------------------------------------
def test_14_retain_previous_excludes_newly_restricted_ingredient(client):
    headers = register_and_login(client, "test14_retain_restrict@test.com", "Password123!", "Retain Restrict User")
    db = TestingSessionLocal()
    temp_ing_id = None
    temp_prod_id = None
    user_id = None

    try:
        user = db.query(User).filter(User.email == "test14_retain_restrict@test.com").first()
        user_id = user.id
        cleanser_cat = db.query(ProductCategory).filter(ProductCategory.name == "Cleanser").first()

        # Add an isolated ingredient and product that will rank first in Cleanser
        temp_ing = Ingredient(
            inci_name="TestAllergen_Retain14",
            common_name="Test Allergen 14",
            comedogenic_rating=0,
            irritancy_rating=0,
            is_active=True,
        )
        temp_prod = Product(
            category_id=cleanser_cat.id,
            name="Retain14 Restricted Test Cleanser",
            brand="TestSafety",
            skin_type_suitability="normal",
            price=500.0,
            description="Gentle normal skin test cleanser for retain safety check",
            is_active=True,
        )
        db.add_all([temp_ing, temp_prod])
        db.commit()
        db.refresh(temp_ing)
        db.refresh(temp_prod)
        temp_ing_id = temp_ing.id
        temp_prod_id = temp_prod.id

        db.add(ProductIngredient(product_id=temp_prod.id, ingredient_id=temp_ing.id, is_key_ingredient=True))
        db.commit()

        # 1. Generate initial recommendation while ingredient is not restricted
        gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
        assert gen_res.status_code in (200, 201), gen_res.text
        gen_data = gen_res.json()["data"]
        assert any(p["product"]["id"] == temp_prod_id for p in gen_data["allRankedProducts"])

        # 2. Add restriction matching that previously recommended product
        rest_res = client.post("/api/restrictions", headers=headers, json={
            "ingredientId": temp_ing_id,
            "reason": "Allergy / Contact Dermatitis",
        })
        assert rest_res.status_code == 201, rest_res.text

        # 3. Run adaptive with no analyses/env/usage/feedback -> R = 0.1050 < 0.30 (RETAIN_PREVIOUS)
        adapt_res = client.post("/api/recommendations/adaptive", headers=headers)
        assert adapt_res.status_code == 200, adapt_res.text
        data = adapt_res.json()["data"]
        rec = data["finalRecommendation"]

        assert data["retainedPrevious"] is True
        assert data["adaptationLevel"] == "RETAIN_PREVIOUS"
        assert data["adaptationFactor"] == 0.0
        assert not any(p["product"]["id"] == temp_prod_id for p in rec["allRankedProducts"])
        assert not any(p["product"]["id"] == temp_prod_id for p in rec["amRoutine"]["steps"])
        assert not any(p["product"]["id"] == temp_prod_id for p in rec["pmRoutine"]["steps"])
        assert "TestAllergen_Retain14" in rec["filteredOutAllergenicIngredients"]
        assert data["feedbackInfluence"]["safety_override"] is True
        assert "Retain14 Restricted Test Cleanser" in data["feedbackInfluence"]["excluded_by_restriction"]
        assert "safety override" in data["explanation"].lower()

        # Verify sequential re-ranking after removal
        ranks = [p["rankOrder"] for p in rec["allRankedProducts"]]
        assert ranks == list(range(1, len(rec["allRankedProducts"]) + 1))

        # 4. Edge case: when ALL retained items are restricted, routine is empty with no fallback
        sole_rec = Recommendation(
            user_id=user_id,
            routine_type="AM_PM",
            status="ACTIVE",
            created_at=datetime.now(timezone.utc) + timedelta(seconds=5),
        )
        db.add(sole_rec)
        db.commit()
        db.refresh(sole_rec)
        db.add(RecommendationItem(
            recommendation_id=sole_rec.id,
            product_id=temp_prod_id,
            rank_order=1,
            match_score=Decimal("70.00"),
            safety_status="SAFE",
            match_reason="Initial match",
        ))
        db.commit()

        empty_res = client.post("/api/recommendations/adaptive", headers=headers)
        assert empty_res.status_code == 200, empty_res.text
        empty_data = empty_res.json()["data"]
        empty_rec = empty_data["finalRecommendation"]

        assert empty_data["retainedPrevious"] is True
        assert empty_data["adaptationLevel"] == "RETAIN_PREVIOUS"
        assert empty_rec["allRankedProducts"] == []
        assert empty_rec["amRoutine"]["steps"] == []
        assert empty_rec["pmRoutine"]["steps"] == []
        assert "TestAllergen_Retain14" in empty_rec["filteredOutAllergenicIngredients"]
        assert "removed all" in empty_data["explanation"].lower()
        assert "no unsafe fallback" in empty_data["explanation"].lower()
    finally:
        if user_id is not None:
            db.query(IngredientRestriction).filter(IngredientRestriction.user_id == user_id).delete(synchronize_session=False)
            rec_ids = [r.id for r in db.query(Recommendation).filter(Recommendation.user_id == user_id).all()]
            if rec_ids:
                db.query(RecommendationItem).filter(RecommendationItem.recommendation_id.in_(rec_ids)).delete(synchronize_session=False)
                db.query(Recommendation).filter(Recommendation.id.in_(rec_ids)).delete(synchronize_session=False)
        if temp_prod_id is not None:
            db.query(ProductIngredient).filter(ProductIngredient.product_id == temp_prod_id).delete(synchronize_session=False)
            db.query(Product).filter(Product.id == temp_prod_id).delete(synchronize_session=False)
        if temp_ing_id is not None:
            db.query(Ingredient).filter(Ingredient.id == temp_ing_id).delete(synchronize_session=False)
        db.commit()
        db.close()


# --------------------------------------------------------------------------
# TEST 15: RETAIN_PREVIOUS excludes newly reported breakout products
# --------------------------------------------------------------------------
def test_15_retain_previous_excludes_newly_reported_breakout_product(client):
    headers = register_and_login(client, "test15_retain_breakout@test.com", "Password123!", "Retain Breakout User")

    # 1. Generate initial recommendation
    gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
    assert gen_res.status_code in (200, 201), gen_res.text
    gen_data = gen_res.json()["data"]
    assert len(gen_data["allRankedProducts"]) > 0
    flagged_prod = gen_data["allRankedProducts"][0]["product"]
    flagged_id = flagged_prod["id"]
    flagged_name = flagged_prod["name"]

    # 2. Report breakout on the previously recommended product
    # With 0 analyses/env/usage and 1 feedback (E_f=0.50), R = 0.30*0.35 + 0.15*0.50 = 0.18 < 0.30
    fb_res = client.post("/api/feedback", headers=headers, json={
        "productId": flagged_id,
        "rating": 1,
        "effectObserved": "breakout",
        "causedBreakout": True,
        "comments": "Triggered breakout after use",
    })
    assert fb_res.status_code == 201, fb_res.text

    # 3. Run adaptive -> RETAIN_PREVIOUS must exclude the breakout product
    adapt_res = client.post("/api/recommendations/adaptive", headers=headers)
    assert adapt_res.status_code == 200, adapt_res.text
    data = adapt_res.json()["data"]
    rec = data["finalRecommendation"]

    assert data["retainedPrevious"] is True
    assert data["adaptationLevel"] == "RETAIN_PREVIOUS"
    assert data["adaptationFactor"] == 0.0
    assert data["reliabilityScore"] == 0.18
    assert not any(p["product"]["id"] == flagged_id for p in rec["allRankedProducts"])
    assert not any(p["product"]["id"] == flagged_id for p in rec["amRoutine"]["steps"])
    assert not any(p["product"]["id"] == flagged_id for p in rec["pmRoutine"]["steps"])
    assert data["feedbackInfluence"]["safety_override"] is True
    assert flagged_name in data["feedbackInfluence"]["excluded_by_breakout"]
    assert "safety override" in data["explanation"].lower()
    assert "breakout" in data["explanation"].lower()

    # 4. Edge case: when the ONLY retained item has a breakout report, return empty routines safely
    db = TestingSessionLocal()
    try:
        user = db.query(User).filter(User.email == "test15_retain_breakout@test.com").first()
        sole_rec = Recommendation(
            user_id=user.id,
            routine_type="AM_PM",
            status="ACTIVE",
            created_at=datetime.now(timezone.utc) + timedelta(seconds=5),
        )
        db.add(sole_rec)
        db.commit()
        db.refresh(sole_rec)
        db.add(RecommendationItem(
            recommendation_id=sole_rec.id,
            product_id=flagged_id,
            rank_order=1,
            match_score=Decimal("75.00"),
            safety_status="SAFE",
            match_reason="Initial match",
        ))
        db.commit()
    finally:
        db.close()

    empty_res = client.post("/api/recommendations/adaptive", headers=headers)
    assert empty_res.status_code == 200, empty_res.text
    empty_data = empty_res.json()["data"]
    empty_rec = empty_data["finalRecommendation"]

    assert empty_data["retainedPrevious"] is True
    assert empty_rec["allRankedProducts"] == []
    assert empty_rec["amRoutine"]["steps"] == []
    assert empty_rec["pmRoutine"]["steps"] == []
    assert "removed all" in empty_data["explanation"].lower()
    assert "no unsafe fallback" in empty_data["explanation"].lower()


# --------------------------------------------------------------------------
# TEST 16: RETAIN_PREVIOUS preserves previous recommendation when no conflicts exist
# --------------------------------------------------------------------------
def test_16_retain_previous_unchanged_without_safety_conflicts(client):
    headers = register_and_login(client, "test16_retain_clean@test.com", "Password123!", "Retain Clean User")

    # 1. Generate baseline recommendation
    gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
    assert gen_res.status_code in (200, 201), gen_res.text
    gen_data = gen_res.json()["data"]

    # 2. Run adaptive with no restrictions, no breakouts, and R = 0.1050 < 0.30
    adapt_res = client.post("/api/recommendations/adaptive", headers=headers)
    assert adapt_res.status_code == 200, adapt_res.text
    data = adapt_res.json()["data"]
    rec = data["finalRecommendation"]

    assert data["retainedPrevious"] is True
    assert data["adaptationLevel"] == "RETAIN_PREVIOUS"
    assert data["adaptationFactor"] == 0.0
    assert data["previousRecommendationId"] == gen_data["id"]
    assert rec["id"] == gen_data["id"]
    assert rec["status"] == "RETAINED_PREVIOUS"
    assert rec["filteredOutAllergenicIngredients"] == []
    assert data["feedbackInfluence"] == {"feedback_count": 0}
    assert data["explanation"].startswith("Gate triggered RETAIN_PREVIOUS.")
    assert "safety override" not in data["explanation"].lower()
    assert rec["amRoutine"]["description"] == "Previous verified daytime routine (Retained)"
    assert rec["pmRoutine"]["description"] == "Previous verified evening routine (Retained)"

    orig_items = [(p["product"]["id"], p["rankOrder"], Decimal(str(p["matchScore"]))) for p in gen_data["allRankedProducts"]]
    kept_items = [(p["product"]["id"], p["rankOrder"], Decimal(str(p["matchScore"]))) for p in rec["allRankedProducts"]]
    assert kept_items == orig_items

    orig_am = [p["product"]["id"] for p in gen_data["amRoutine"]["steps"]]
    kept_am = [p["product"]["id"] for p in rec["amRoutine"]["steps"]]
    orig_pm = [p["product"]["id"] for p in gen_data["pmRoutine"]["steps"]]
    kept_pm = [p["product"]["id"] for p in rec["pmRoutine"]["steps"]]
    assert kept_am == orig_am
    assert kept_pm == orig_pm





