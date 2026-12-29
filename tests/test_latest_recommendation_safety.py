from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app
from app.models import (
    Feedback,
    Ingredient,
    IngredientRestriction,
    Product,
    ProductCategory,
    ProductIngredient,
    Recommendation,
    RecommendationItem,
    User,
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


def test_latest_recommendation_requires_auth():
    anon_client = TestClient(app)
    res = anon_client.get("/api/recommendations/latest")
    assert res.status_code == 401


def test_latest_recommendation_excludes_newly_restricted_product_without_mutating_db(client):
    headers, user_id = _register_and_headers(
        "latest_restrict@test.com", "Password123!", "Latest Restrict User"
    )
    db = TestingSessionLocal()
    temp_ing_id = None
    temp_prod_id = None

    try:
        cleanser_cat = db.query(ProductCategory).filter(ProductCategory.name == "Cleanser").first()
        temp_ing = Ingredient(
            inci_name="TestAllergen_LatestRec",
            common_name="Test Allergen Latest",
            comedogenic_rating=0,
            irritancy_rating=0,
            is_active=True,
        )
        temp_prod = Product(
            category_id=cleanser_cat.id,
            name="LatestRec Restricted Test Cleanser",
            brand="TestSafety",
            skin_type_suitability="normal",
            price=500.0,
            description="Gentle normal skin test cleanser for latest endpoint check",
            is_active=True,
        )
        db.add_all([temp_ing, temp_prod])
        db.commit()
        db.refresh(temp_ing)
        db.refresh(temp_prod)
        temp_ing_id = temp_ing.id
        temp_prod_id = temp_prod.id

        db.add(ProductIngredient(product_id=temp_prod_id, ingredient_id=temp_ing_id, is_key_ingredient=True))
        db.commit()

        gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
        assert gen_res.status_code in (200, 201), gen_res.text
        gen_data = gen_res.json()["data"]
        rec_id = gen_data["id"]
        orig_db_count = db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == rec_id
        ).count()
        assert any(p["product"]["id"] == temp_prod_id for p in gen_data["allRankedProducts"])

        # Add restriction AFTER recommendation was saved
        rest_res = client.post("/api/restrictions", headers=headers, json={
            "ingredientId": temp_ing_id,
            "reason": "Allergy / Contact Dermatitis",
        })
        assert rest_res.status_code == 201, rest_res.text

        latest_res = client.get("/api/recommendations/latest", headers=headers)
        assert latest_res.status_code == 200, latest_res.text
        body = latest_res.json()
        data = body["data"]

        assert data["id"] == rec_id
        assert not any(p["product"]["id"] == temp_prod_id for p in data["allRankedProducts"])
        assert not any(p["product"]["id"] == temp_prod_id for p in data["amRoutine"]["steps"])
        assert not any(p["product"]["id"] == temp_prod_id for p in data["pmRoutine"]["steps"])
        assert "TestAllergen_LatestRec" in data["filteredOutAllergenicIngredients"]
        assert "LatestRec Restricted Test Cleanser" in body["message"]
        assert "TestAllergen_LatestRec" in body["message"]
        assert "no unsafe fallback" in body["message"].lower()
        assert [p["rankOrder"] for p in data["allRankedProducts"]] == list(
            range(1, len(data["allRankedProducts"]) + 1)
        )

        # Stored DB recommendation items must remain untouched
        db.expire_all()
        after_db_count = db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == rec_id
        ).count()
        assert after_db_count == orig_db_count
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == rec_id,
            RecommendationItem.product_id == temp_prod_id,
        ).count() == 1

        # Edge case: ALL saved products restricted -> empty lists, no unsafe fallback, DB untouched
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

        empty_res = client.get("/api/recommendations/latest", headers=headers)
        assert empty_res.status_code == 200, empty_res.text
        empty_body = empty_res.json()
        empty_data = empty_body["data"]

        assert empty_data["id"] == sole_rec.id
        assert empty_data["allRankedProducts"] == []
        assert empty_data["amRoutine"]["steps"] == []
        assert empty_data["pmRoutine"]["steps"] == []
        assert "removed all" in empty_body["message"].lower()
        assert "no unsafe fallback" in empty_body["message"].lower()
        assert "no safe am products" in empty_data["amRoutine"]["description"].lower()
        assert "no safe pm products" in empty_data["pmRoutine"]["description"].lower()

        # Sole item still stored in DB history
        db.expire_all()
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == sole_rec.id
        ).count() == 1
    finally:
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


def test_latest_recommendation_excludes_breakout_product_without_mutating_db(client):
    headers, user_id = _register_and_headers(
        "latest_breakout@test.com", "Password123!", "Latest Breakout User"
    )
    gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
    assert gen_res.status_code in (200, 201), gen_res.text
    gen_data = gen_res.json()["data"]
    rec_id = gen_data["id"]
    flagged_prod = gen_data["allRankedProducts"][0]["product"]
    flagged_id = flagged_prod["id"]
    flagged_name = flagged_prod["name"]

    db = TestingSessionLocal()
    try:
        orig_count = db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == rec_id
        ).count()
    finally:
        db.close()

    fb_res = client.post("/api/feedback", headers=headers, json={
        "productId": flagged_id,
        "rating": 1,
        "effectObserved": "breakout",
        "causedBreakout": True,
        "comments": "Breakout after application",
    })
    assert fb_res.status_code == 201, fb_res.text

    latest_res = client.get("/api/recommendations/latest", headers=headers)
    assert latest_res.status_code == 200, latest_res.text
    body = latest_res.json()
    data = body["data"]

    assert data["id"] == rec_id
    assert not any(p["product"]["id"] == flagged_id for p in data["allRankedProducts"])
    assert not any(p["product"]["id"] == flagged_id for p in data["amRoutine"]["steps"])
    assert not any(p["product"]["id"] == flagged_id for p in data["pmRoutine"]["steps"])
    assert flagged_name in body["message"]
    assert "breakout" in body["message"].lower()
    assert "no unsafe fallback" in body["message"].lower()

    # DB history untouched
    db = TestingSessionLocal()
    try:
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == rec_id
        ).count() == orig_count
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == rec_id,
            RecommendationItem.product_id == flagged_id,
        ).count() == 1

        # Edge case: ONLY item has a breakout -> empty lists returned safely, DB intact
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
            product_id=flagged_id,
            rank_order=1,
            match_score=Decimal("80.00"),
            safety_status="SAFE",
            match_reason="Initial match",
        ))
        db.commit()
        sole_rec_id = sole_rec.id
    finally:
        db.close()

    empty_res = client.get("/api/recommendations/latest", headers=headers)
    assert empty_res.status_code == 200, empty_res.text
    empty_body = empty_res.json()
    empty_data = empty_body["data"]

    assert empty_data["id"] == sole_rec_id
    assert empty_data["allRankedProducts"] == []
    assert empty_data["amRoutine"]["steps"] == []
    assert empty_data["pmRoutine"]["steps"] == []
    assert "removed all" in empty_body["message"].lower()
    assert "no unsafe fallback" in empty_body["message"].lower()

    db = TestingSessionLocal()
    try:
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == sole_rec_id
        ).count() == 1
    finally:
        db.close()


def test_latest_recommendation_unchanged_without_conflicts(client):
    headers, _ = _register_and_headers(
        "latest_clean@test.com", "Password123!", "Latest Clean User"
    )
    gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
    assert gen_res.status_code in (200, 201), gen_res.text
    gen_data = gen_res.json()["data"]

    latest_res = client.get("/api/recommendations/latest", headers=headers)
    assert latest_res.status_code == 200, latest_res.text
    body = latest_res.json()
    data = body["data"]

    assert body["message"] == "Latest recommendations retrieved"
    assert data["id"] == gen_data["id"]
    assert data["status"] == "ACTIVE"
    assert data["filteredOutAllergenicIngredients"] == []
    assert data["amRoutine"]["description"] == "Daily daytime protective and hydrating routine"
    assert data["pmRoutine"]["description"] == "Nighttime restorative, cell renewal and barrier routine"

    orig_items = [(p["product"]["id"], p["rankOrder"], Decimal(str(p["matchScore"]))) for p in gen_data["allRankedProducts"]]
    latest_items = [(p["product"]["id"], p["rankOrder"], Decimal(str(p["matchScore"]))) for p in data["allRankedProducts"]]
    assert latest_items == orig_items
    assert [p["product"]["id"] for p in data["amRoutine"]["steps"]] == [
        p["product"]["id"] for p in gen_data["amRoutine"]["steps"]
    ]
    assert [p["product"]["id"] for p in data["pmRoutine"]["steps"]] == [
        p["product"]["id"] for p in gen_data["pmRoutine"]["steps"]
    ]


def test_latest_recommendation_isolates_user_restrictions_and_breakouts(client):
    headers_a, user_a_id = _register_and_headers(
        "latest_iso_a@test.com", "Password123!", "Latest Iso A"
    )
    headers_b, user_b_id = _register_and_headers(
        "latest_iso_b@test.com", "Password123!", "Latest Iso B"
    )
    db = TestingSessionLocal()
    temp_ing_id = None
    temp_prod_id = None

    try:
        cleanser_cat = db.query(ProductCategory).filter(ProductCategory.name == "Cleanser").first()
        temp_ing = Ingredient(
            inci_name="TestAllergen_LatestIso",
            common_name="Test Allergen Iso",
            comedogenic_rating=0,
            irritancy_rating=0,
            is_active=True,
        )
        temp_prod = Product(
            category_id=cleanser_cat.id,
            name="LatestIso Shared Cleanser",
            brand="TestSafety",
            skin_type_suitability="normal",
            price=500.0,
            description="Gentle normal skin shared test cleanser",
            is_active=True,
        )
        db.add_all([temp_ing, temp_prod])
        db.commit()
        db.refresh(temp_ing)
        db.refresh(temp_prod)
        temp_ing_id = temp_ing.id
        temp_prod_id = temp_prod.id
        db.add(ProductIngredient(product_id=temp_prod_id, ingredient_id=temp_ing_id, is_key_ingredient=True))
        db.commit()

        # Both users generate recommendations containing temp_prod
        gen_a = client.post("/api/recommendations/generate", headers=headers_a, json={})
        gen_b = client.post("/api/recommendations/generate", headers=headers_b, json={})
        assert gen_a.status_code in (200, 201) and gen_b.status_code in (200, 201)
        assert any(p["product"]["id"] == temp_prod_id for p in gen_a.json()["data"]["allRankedProducts"])
        assert any(p["product"]["id"] == temp_prod_id for p in gen_b.json()["data"]["allRankedProducts"])

        # Only User B adds restriction AND reports breakout on temp_prod
        assert client.post("/api/restrictions", headers=headers_b, json={
            "ingredientId": temp_ing_id,
            "reason": "Allergy",
        }).status_code == 201
        assert client.post("/api/feedback", headers=headers_b, json={
            "productId": temp_prod_id,
            "rating": 1,
            "effectObserved": "breakout",
            "causedBreakout": True,
        }).status_code == 201

        # User B has temp_prod excluded (both restriction & breakout recorded in message)
        res_b = client.get("/api/recommendations/latest", headers=headers_b)
        assert res_b.status_code == 200
        assert not any(p["product"]["id"] == temp_prod_id for p in res_b.json()["data"]["allRankedProducts"])
        assert "TestAllergen_LatestIso" in res_b.json()["data"]["filteredOutAllergenicIngredients"]
        assert "breakout" in res_b.json()["message"].lower()

        # User A is completely unaffected even if passing User B's user_id query param
        res_a = client.get(f"/api/recommendations/latest?user_id={user_b_id}", headers=headers_a)
        assert res_a.status_code == 200
        body_a = res_a.json()
        assert body_a["message"] == "Latest recommendations retrieved"
        assert body_a["data"]["filteredOutAllergenicIngredients"] == []
        assert any(p["product"]["id"] == temp_prod_id for p in body_a["data"]["allRankedProducts"])
    finally:
        db.query(IngredientRestriction).filter(
            IngredientRestriction.user_id.in_([user_a_id, user_b_id])
        ).delete(synchronize_session=False)
        db.query(Feedback).filter(Feedback.user_id.in_([user_a_id, user_b_id])).delete(synchronize_session=False)
        rec_ids = [r.id for r in db.query(Recommendation).filter(
            Recommendation.user_id.in_([user_a_id, user_b_id])
        ).all()]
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
