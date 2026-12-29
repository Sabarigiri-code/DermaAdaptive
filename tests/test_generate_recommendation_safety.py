from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app
from app.models import (
    Feedback,
    Ingredient,
    IngredientRestriction,
    Product,
    ProductIngredient,
    Recommendation,
    RecommendationItem,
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
    db.query(Feedback).filter(Feedback.user_id == user_id).delete(synchronize_session=False)
    db.query(IngredientRestriction).filter(IngredientRestriction.user_id == user_id).delete(synchronize_session=False)
    rec_ids = [r.id for r in db.query(Recommendation).filter(Recommendation.user_id == user_id).all()]
    if rec_ids:
        db.query(RecommendationItem).filter(RecommendationItem.recommendation_id.in_(rec_ids)).delete(synchronize_session=False)
        db.query(Recommendation).filter(Recommendation.id.in_(rec_ids)).delete(synchronize_session=False)
    db.commit()


def test_generate_recommendation_requires_auth():
    anon_client = TestClient(app)
    res = anon_client.post("/api/recommendations/generate", json={})
    assert res.status_code == 401


def test_generate_recommendation_excludes_breakout_product_without_mutating_history(client):
    headers, user_id = _register_and_headers(
        "gen_breakout@test.com", "Password123!", "Generate Breakout User"
    )
    db = TestingSessionLocal()
    try:
        # Baseline generation (creates stored history record)
        base_res = client.post("/api/recommendations/generate", headers=headers, json={})
        assert base_res.status_code in (200, 201), base_res.text
        base_data = base_res.json()["data"]
        base_rec_id = base_data["id"]
        orig_item_count = len(base_data["allRankedProducts"])
        assert orig_item_count >= 2

        flagged_prod = base_data["allRankedProducts"][0]["product"]
        flagged_id = flagged_prod["id"]
        flagged_name = flagged_prod["name"]

        # Submit breakout feedback for the top-ranked product
        fb_res = client.post("/api/feedback", headers=headers, json={
            "productId": flagged_id,
            "rating": 1,
            "effectObserved": "breakout",
            "causedBreakout": True,
            "comments": "Triggered breakouts",
        })
        assert fb_res.status_code == 201, fb_res.text
        fb_id = fb_res.json()["data"]["id"]

        # Regenerate standard recommendations
        gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
        assert gen_res.status_code in (200, 201), gen_res.text
        body = gen_res.json()
        data = body["data"]

        assert data["id"] != base_rec_id
        assert len(data["allRankedProducts"]) == orig_item_count - 1
        assert not any(p["product"]["id"] == flagged_id for p in data["allRankedProducts"])
        assert not any(p["product"]["id"] == flagged_id for p in data["amRoutine"]["steps"])
        assert not any(p["product"]["id"] == flagged_id for p in data["pmRoutine"]["steps"])
        assert [p["rankOrder"] for p in data["allRankedProducts"]] == list(
            range(1, len(data["allRankedProducts"]) + 1)
        )
        assert flagged_name in body["message"]
        assert "breakout" in body["message"].lower()
        assert "no unsafe fallback" in body["message"].lower()

        # Verify newly saved RecommendationItem rows exclude breakout product
        db.expire_all()
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == data["id"],
            RecommendationItem.product_id == flagged_id,
        ).count() == 0

        # Verify stored Feedback and prior recommendation history were NOT modified
        stored_fb = db.query(Feedback).filter(Feedback.id == fb_id).first()
        assert stored_fb is not None
        assert stored_fb.caused_breakout is True
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == base_rec_id
        ).count() == orig_item_count
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == base_rec_id,
            RecommendationItem.product_id == flagged_id,
        ).count() == 1
    finally:
        _cleanup_user(db, user_id)
        db.close()


def test_generate_recommendation_preserves_behavior_without_breakouts(client):
    headers, user_id = _register_and_headers(
        "gen_clean@test.com", "Password123!", "Generate Clean User"
    )
    db = TestingSessionLocal()
    try:
        res1 = client.post("/api/recommendations/generate", headers=headers, json={})
        assert res1.status_code in (200, 201), res1.text
        body1 = res1.json()
        data1 = body1["data"]

        assert body1["message"] == "Recommendations generated successfully"
        assert data1["filteredOutAllergenicIngredients"] == []
        assert data1["amRoutine"]["description"] == "Daily daytime protective and hydrating routine"
        assert data1["pmRoutine"]["description"] == "Nighttime restorative, cell renewal and barrier routine"

        # Non-breakout positive feedback must NOT exclude any product
        first_prod_id = data1["allRankedProducts"][0]["product"]["id"]
        fb_res = client.post("/api/feedback", headers=headers, json={
            "productId": first_prod_id,
            "rating": 5,
            "effectObserved": "improved",
            "causedBreakout": False,
            "comments": "Works well",
        })
        assert fb_res.status_code == 201, fb_res.text

        res2 = client.post("/api/recommendations/generate", headers=headers, json={})
        assert res2.status_code in (200, 201), res2.text
        body2 = res2.json()
        data2 = body2["data"]

        assert body2["message"] == "Recommendations generated successfully"
        assert data2["amRoutine"]["description"] == "Daily daytime protective and hydrating routine"
        assert data2["pmRoutine"]["description"] == "Nighttime restorative, cell renewal and barrier routine"

        items1 = [(p["product"]["id"], p["rankOrder"], Decimal(str(p["matchScore"]))) for p in data1["allRankedProducts"]]
        items2 = [(p["product"]["id"], p["rankOrder"], Decimal(str(p["matchScore"]))) for p in data2["allRankedProducts"]]
        assert items2 == items1
        assert [p["product"]["id"] for p in data2["amRoutine"]["steps"]] == [
            p["product"]["id"] for p in data1["amRoutine"]["steps"]
        ]
        assert [p["product"]["id"] for p in data2["pmRoutine"]["steps"]] == [
            p["product"]["id"] for p in data1["pmRoutine"]["steps"]
        ]
    finally:
        _cleanup_user(db, user_id)
        db.close()


def test_generate_recommendation_isolates_breakouts_across_users(client):
    headers_a, user_a_id = _register_and_headers(
        "gen_iso_a@test.com", "Password123!", "Generate Iso A"
    )
    headers_b, user_b_id = _register_and_headers(
        "gen_iso_b@test.com", "Password123!", "Generate Iso B"
    )
    db = TestingSessionLocal()
    try:
        base_b = client.post("/api/recommendations/generate", headers=headers_b, json={})
        assert base_b.status_code in (200, 201), base_b.text
        target_prod_id = base_b.json()["data"]["allRankedProducts"][0]["product"]["id"]

        # Only User A reports breakout on target_prod_id
        fb_res = client.post("/api/feedback", headers=headers_a, json={
            "productId": target_prod_id,
            "rating": 1,
            "effectObserved": "breakout",
            "causedBreakout": True,
            "comments": "Breakout for User A only",
        })
        assert fb_res.status_code == 201, fb_res.text

        res_a = client.post("/api/recommendations/generate", headers=headers_a, json={})
        assert res_a.status_code in (200, 201), res_a.text
        data_a = res_a.json()["data"]
        assert not any(p["product"]["id"] == target_prod_id for p in data_a["allRankedProducts"])
        assert not any(p["product"]["id"] == target_prod_id for p in data_a["amRoutine"]["steps"])
        assert not any(p["product"]["id"] == target_prod_id for p in data_a["pmRoutine"]["steps"])

        # User B must still receive target_prod_id unaffected
        res_b = client.post("/api/recommendations/generate", headers=headers_b, json={})
        assert res_b.status_code in (200, 201), res_b.text
        body_b = res_b.json()
        data_b = body_b["data"]
        assert body_b["message"] == "Recommendations generated successfully"
        assert any(p["product"]["id"] == target_prod_id for p in data_b["allRankedProducts"])
    finally:
        _cleanup_user(db, user_a_id)
        _cleanup_user(db, user_b_id)
        db.close()


def test_generate_recommendation_all_products_excluded_returns_empty_lists(client):
    headers, user_id = _register_and_headers(
        "gen_all_excl@test.com", "Password123!", "Generate All Excluded User"
    )
    db = TestingSessionLocal()
    temp_ing_id = None
    linked_prod_ids = []
    try:
        active_products = db.query(Product).filter(Product.is_active == True).all()
        assert len(active_products) >= 2

        # Restrict one product via ingredient, exclude all remaining via breakout reports
        temp_ing = Ingredient(
            inci_name="TestAllergen_GenAllExcluded",
            common_name="Test Allergen Gen",
            comedogenic_rating=0,
            irritancy_rating=0,
            is_active=True,
        )
        db.add(temp_ing)
        db.commit()
        db.refresh(temp_ing)
        temp_ing_id = temp_ing.id

        restricted_prod = active_products[0]
        db.add(ProductIngredient(
            product_id=restricted_prod.id,
            ingredient_id=temp_ing_id,
            is_key_ingredient=True,
        ))
        linked_prod_ids.append(restricted_prod.id)
        db.add(IngredientRestriction(
            user_id=user_id,
            ingredient_id=temp_ing_id,
            reason="Allergy",
        ))
        for prod in active_products[1:]:
            db.add(Feedback(
                user_id=user_id,
                product_id=prod.id,
                rating=1,
                effect_observed="breakout",
                caused_breakout=True,
                comments="Breakout reported",
            ))
        db.commit()

        res = client.post("/api/recommendations/generate", headers=headers, json={})
        assert res.status_code in (200, 201), res.text
        body = res.json()
        data = body["data"]

        assert data["allRankedProducts"] == []
        assert data["amRoutine"]["steps"] == []
        assert data["pmRoutine"]["steps"] == []
        assert "TestAllergen_GenAllExcluded" in data["filteredOutAllergenicIngredients"]
        assert "no safe products remain" in body["message"].lower()
        assert "no unsafe fallback" in body["message"].lower()
        assert "TestAllergen_GenAllExcluded" in body["message"]
        assert "breakout" in body["message"].lower()
        assert "no safe am products" in data["amRoutine"]["description"].lower()
        assert "no safe pm products" in data["pmRoutine"]["description"].lower()

        db.expire_all()
        assert db.query(RecommendationItem).filter(
            RecommendationItem.recommendation_id == data["id"]
        ).count() == 0
    finally:
        _cleanup_user(db, user_id)
        if temp_ing_id is not None:
            for pid in linked_prod_ids:
                db.query(ProductIngredient).filter(
                    ProductIngredient.product_id == pid,
                    ProductIngredient.ingredient_id == temp_ing_id,
                ).delete(synchronize_session=False)
            db.query(Ingredient).filter(Ingredient.id == temp_ing_id).delete(synchronize_session=False)
            db.commit()
        db.close()
