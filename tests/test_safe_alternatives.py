from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.db import Base, get_db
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
    Routine,
    RoutineItem,
    SkinProfile,
    User,
    UserProfile,
)


PRODUCTS_HTML = Path(__file__).resolve().parent.parent / "static" / "products.html"


def _setup_test_db(tmp_path):
    db_path = tmp_path / "safe_alternatives.db"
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


def _teardown_test_db(engine, prev_override):
    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    else:
        app.dependency_overrides.pop(get_db, None)
    engine.dispose()


def _seed_alt_fixture(db):
    cat_moist = ProductCategory(name="Moisturizer", step_order=4)
    cat_sun = ProductCategory(name="Sunscreen", step_order=5)
    cat_clean = ProductCategory(name="Cleanser", step_order=1)
    db.add_all([cat_moist, cat_sun, cat_clean])
    db.flush()

    ing_niacin = Ingredient(inci_name="Niacinamide", common_name="Vitamin B3", comedogenic_rating=0, irritancy_rating=0)
    ing_glyc = Ingredient(inci_name="Glycerin", common_name="Glycerin", comedogenic_rating=0, irritancy_rating=0)
    ing_ceramide = Ingredient(inci_name="Ceramide NP", common_name="Ceramide", comedogenic_rating=0, irritancy_rating=0)
    db.add_all([ing_niacin, ing_glyc, ing_ceramide])
    db.flush()

    p_target = Product(
        name="CeraVe PM Facial Moisturizing Lotion",
        brand="CeraVe",
        category_id=cat_moist.id,
        skin_type_suitability="all",
        price=Decimal("650.00"),
        description="Lightweight night moisturizing lotion with ceramides and niacinamide",
        is_active=True,
    )
    p_safe_low_am = Product(
        name="Hydro Water Gel Moisturizer",
        brand="BrandA",
        category_id=cat_moist.id,
        skin_type_suitability="oily",
        price=Decimal("520.00"),
        description="Oil-free water gel moisturizer for daytime hydration and acne-prone skin",
        is_active=True,
    )
    p_safe_low_pm = Product(
        name="Gentle Barrier Recovery Cream",
        brand="BrandB",
        category_id=cat_moist.id,
        skin_type_suitability="oily",
        price=Decimal("580.00"),
        description="Night restorative barrier repair cream for soothing skin",
        is_active=True,
    )
    p_restricted = Product(
        name="Niacinamide Calm Lotion",
        brand="BrandC",
        category_id=cat_moist.id,
        skin_type_suitability="oily",
        price=Decimal("450.00"),
        description="Calming lotion with niacinamide",
        is_active=True,
    )
    p_breakout = Product(
        name="Breakout Trigger Gel",
        brand="BrandD",
        category_id=cat_moist.id,
        skin_type_suitability="oily",
        price=Decimal("400.00"),
        description="Lightweight daytime oil-free gel",
        is_active=True,
    )
    p_expensive = Product(
        name="Luxury Barrier Cream",
        brand="BrandE",
        category_id=cat_moist.id,
        skin_type_suitability="oily",
        price=Decimal("1450.00"),
        description="Rich restorative night barrier cream",
        is_active=True,
    )
    p_other_cat = Product(
        name="Safe Gentle Cleanser",
        brand="BrandF",
        category_id=cat_clean.id,
        skin_type_suitability="oily",
        price=Decimal("350.00"),
        description="Gentle hydrating cleanser",
        is_active=True,
    )
    p_sun = Product(
        name="Daily Fluid SPF 50",
        brand="BrandG",
        category_id=cat_sun.id,
        skin_type_suitability="all",
        price=Decimal("850.00"),
        description="Broad spectrum daytime sunscreen SPF 50",
        is_active=True,
    )
    db.add_all([
        p_target, p_safe_low_am, p_safe_low_pm, p_restricted,
        p_breakout, p_expensive, p_other_cat, p_sun,
    ])
    db.flush()

    db.add_all([
        ProductIngredient(product_id=p_target.id, ingredient_id=ing_niacin.id, is_key_ingredient=True),
        ProductIngredient(product_id=p_safe_low_am.id, ingredient_id=ing_glyc.id, is_key_ingredient=True),
        ProductIngredient(product_id=p_safe_low_pm.id, ingredient_id=ing_ceramide.id, is_key_ingredient=True),
        ProductIngredient(product_id=p_restricted.id, ingredient_id=ing_niacin.id, is_key_ingredient=True),
        ProductIngredient(product_id=p_breakout.id, ingredient_id=ing_glyc.id, is_key_ingredient=True),
        ProductIngredient(product_id=p_expensive.id, ingredient_id=ing_ceramide.id, is_key_ingredient=True),
        ProductIngredient(product_id=p_other_cat.id, ingredient_id=ing_glyc.id, is_key_ingredient=True),
        ProductIngredient(product_id=p_sun.id, ingredient_id=ing_glyc.id, is_key_ingredient=True),
    ])

    u1 = User(email="alt_u1@test.com", password_hash=hash_password("pw"), full_name="Alt User 1", role="ROLE_USER", is_active=True)
    u2 = User(email="alt_u2@test.com", password_hash=hash_password("pw"), full_name="Alt User 2", role="ROLE_USER", is_active=True)
    db.add_all([u1, u2])
    db.flush()

    # u1: oily skin, acne concern, LOW INR budget (<= 600), restricted Niacinamide, breakout on p_breakout
    db.add_all([
        UserProfile(user_id=u1.id, budget_level="LOW"),
        SkinProfile(user_id=u1.id, self_reported_skin_type="oily", primary_concerns="acne", sensitivity_level="MODERATE"),
        IngredientRestriction(user_id=u1.id, ingredient_id=ing_niacin.id, reason="Sensitivity"),
        Feedback(user_id=u1.id, product_id=p_breakout.id, rating=1, effect_observed="breakout", caused_breakout=True),
        # u2: MEDIUM budget, no restrictions, no breakouts
        UserProfile(user_id=u2.id, budget_level="MEDIUM"),
        SkinProfile(user_id=u2.id, self_reported_skin_type="normal", primary_concerns="hydration", sensitivity_level="LOW"),
    ])

    # Existing active recommendation & saved routine for u1 must NOT be auto-modified
    rec = Recommendation(user_id=u1.id, routine_type="AM_PM", status="ACTIVE")
    db.add(rec)
    db.flush()
    db.add(RecommendationItem(
        recommendation_id=rec.id,
        product_id=p_target.id,
        rank_order=1,
        match_score=Decimal("70.00"),
        safety_status="SAFE",
        match_reason="Prior",
        supporting_factors="Prior",
    ))

    routine = Routine(user_id=u1.id, name="My Saved PM", routine_type="PM", is_active=True)
    db.add(routine)
    db.flush()
    db.add(RoutineItem(routine_id=routine.id, product_id=p_target.id, order_index=1))

    db.commit()
    return {
        "u1_id": u1.id,
        "u2_id": u2.id,
        "t1": create_access_token(u1.email),
        "t2": create_access_token(u2.email),
        "target_id": p_target.id,
        "safe_am_id": p_safe_low_am.id,
        "safe_pm_id": p_safe_low_pm.id,
        "restricted_id": p_restricted.id,
        "breakout_id": p_breakout.id,
        "expensive_id": p_expensive.id,
        "other_cat_id": p_other_cat.id,
        "sunscreen_id": p_sun.id,
        "rec_id": rec.id,
        "routine_id": routine.id,
    }


def test_safe_alternatives_filters_restrictions_breakouts_budget_category_and_slot(tmp_path):
    engine, Session, prev = _setup_test_db(tmp_path)
    try:
        db = Session()
        try:
            fx = _seed_alt_fixture(db)
        finally:
            db.close()

        client = TestClient(app)

        # Requires authentication
        anon = client.get(f"/api/products/{fx['target_id']}/alternatives")
        assert anon.status_code == 401

        # AM alternatives for u1 (oily, LOW <= 600, Niacinamide restricted, p_breakout reported)
        res_am = client.get(
            f"/api/products/{fx['target_id']}/alternatives?slot=AM",
            headers={"Authorization": f"Bearer {fx['t1']}"},
        )
        assert res_am.status_code == 200, res_am.text
        data_am = res_am.json()["data"]
        assert data_am["targetStatus"] == "RESTRICTED"
        assert any("Niacinamide" in r for r in data_am["targetExclusionReasons"])
        assert data_am["excludedByRestrictionCount"] == 1
        assert data_am["excludedByBreakoutCount"] == 1
        assert data_am["excludedByBudgetCount"] == 1
        assert data_am["excludedBySlotCount"] == 1

        alt_ids_am = [a["product"]["id"] for a in data_am["alternatives"]]
        assert alt_ids_am == [fx["safe_am_id"]]
        reasons_am = " ".join(data_am["alternatives"][0]["reasons"])
        assert "Same category: Moisturizer" in reasons_am
        assert "LOW INR budget" in reasons_am
        assert "AM routine slot" in reasons_am

        # PM alternatives for u1 include PM recovery cream (not excluded by PM slot)
        res_pm = client.get(
            f"/api/products/{fx['target_id']}/alternatives?slot=PM",
            headers={"Authorization": f"Bearer {fx['t1']}"},
        )
        assert res_pm.status_code == 200
        alt_ids_pm = [a["product"]["id"] for a in res_pm.json()["data"]["alternatives"]]
        assert fx["safe_pm_id"] in alt_ids_pm
        assert fx["restricted_id"] not in alt_ids_pm
        assert fx["breakout_id"] not in alt_ids_pm
        assert fx["expensive_id"] not in alt_ids_pm
        assert fx["other_cat_id"] not in alt_ids_pm

        # User isolation: u2 (no restrictions/breakouts, MEDIUM budget) still sees restricted/breakout products
        res_u2 = client.get(
            f"/api/products/{fx['target_id']}/alternatives",
            headers={"Authorization": f"Bearer {fx['t2']}"},
        )
        assert res_u2.status_code == 200
        alt_ids_u2 = {a["product"]["id"] for a in res_u2.json()["data"]["alternatives"]}
        assert fx["restricted_id"] in alt_ids_u2
        assert fx["breakout_id"] in alt_ids_u2
        assert res_u2.json()["data"]["targetStatus"] == "ACTIVE_SAFE"

        # Active recommendation and saved routine were NOT automatically modified
        db = Session()
        try:
            rec_item = db.query(RecommendationItem).filter(RecommendationItem.recommendation_id == fx["rec_id"]).first()
            saved_item = db.query(RoutineItem).filter(RoutineItem.routine_id == fx["routine_id"]).first()
            assert rec_item.product_id == fx["target_id"]
            assert saved_item.product_id == fx["target_id"]
        finally:
            db.close()
    finally:
        _teardown_test_db(engine, prev)


def test_no_safe_alternative_behavior_and_sunscreen_pm_rule(tmp_path):
    engine, Session, prev = _setup_test_db(tmp_path)
    try:
        db = Session()
        try:
            fx = _seed_alt_fixture(db)
            # Also report breakout on the only safe AM moisturizer for u1
            db.add(Feedback(
                user_id=fx["u1_id"],
                product_id=fx["safe_am_id"],
                rating=1,
                effect_observed="breakout",
                caused_breakout=True,
            ))
            db.commit()
        finally:
            db.close()

        client = TestClient(app)

        # Now NO safe AM moisturizer remains for u1 -> empty list, no unsafe fallbacks
        res = client.get(
            f"/api/products/{fx['target_id']}/alternatives?slot=AM",
            headers={"Authorization": f"Bearer {fx['t1']}"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["data"]["alternatives"] == []
        assert "no safe alternative" in body["message"].lower()
        assert "no unsafe fallback" in body["message"].lower()

        # Sunscreen in PM slot returns empty list with explicit AM-only message
        sun_pm = client.get(
            f"/api/products/{fx['sunscreen_id']}/alternatives?slot=PM",
            headers={"Authorization": f"Bearer {fx['t1']}"},
        )
        assert sun_pm.status_code == 200
        assert sun_pm.json()["data"]["alternatives"] == []
        assert "am routine only" in sun_pm.json()["message"].lower()

        # Invalid slot rejected with 400
        bad_slot = client.get(
            f"/api/products/{fx['target_id']}/alternatives?slot=NOON",
            headers={"Authorization": f"Bearer {fx['t1']}"},
        )
        assert bad_slot.status_code == 400
    finally:
        _teardown_test_db(engine, prev)


def test_user_initiated_saved_routine_swap_enforces_safety_and_ownership(tmp_path):
    engine, Session, prev = _setup_test_db(tmp_path)
    try:
        db = Session()
        try:
            fx = _seed_alt_fixture(db)
        finally:
            db.close()

        client = TestClient(app)

        # Cross-user swap rejected (403)
        cross = client.patch(
            f"/api/routines/{fx['routine_id']}/replace-item",
            headers={"Authorization": f"Bearer {fx['t2']}"},
            json={"oldProductId": fx["target_id"], "newProductId": fx["safe_pm_id"]},
        )
        assert cross.status_code == 403

        # Unsafe replacement (restricted ingredient) rejected (400)
        unsafe_r = client.patch(
            f"/api/routines/{fx['routine_id']}/replace-item",
            headers={"Authorization": f"Bearer {fx['t1']}"},
            json={"oldProductId": fx["target_id"], "newProductId": fx["restricted_id"]},
        )
        assert unsafe_r.status_code == 400

        # Unsafe replacement (breakout reported) rejected (400)
        unsafe_b = client.patch(
            f"/api/routines/{fx['routine_id']}/replace-item",
            headers={"Authorization": f"Bearer {fx['t1']}"},
            json={"oldProductId": fx["target_id"], "newProductId": fx["breakout_id"]},
        )
        assert unsafe_b.status_code == 400

        # Valid safe swap updates ONLY the saved routine item; active Recommendation stays untouched
        ok = client.patch(
            f"/api/routines/{fx['routine_id']}/replace-item",
            headers={"Authorization": f"Bearer {fx['t1']}"},
            json={"oldProductId": fx["target_id"], "newProductId": fx["safe_pm_id"]},
        )
        assert ok.status_code == 200, ok.text
        updated_ids = [i["productId"] for i in ok.json()["data"]["items"]]
        assert updated_ids == [fx["safe_pm_id"]]

        db = Session()
        try:
            rec_item = db.query(RecommendationItem).filter(RecommendationItem.recommendation_id == fx["rec_id"]).first()
            assert rec_item.product_id == fx["target_id"]
        finally:
            db.close()
    finally:
        _teardown_test_db(engine, prev)


def test_products_html_safe_alternative_finder_wiring():
    html = PRODUCTS_HTML.read_text(encoding="utf-8")
    assert 'id="altFinderSection"' in html
    assert 'id="altSlotSelect"' in html
    assert 'id="btnFindAlternatives"' in html
    assert 'id="modalAlternatives"' in html
    assert "async function loadSafeAlternatives()" in html
    assert "async function applyAlternativeToRoutine(newProductId)" in html
    assert "/api/products/${currentModalProductId}/alternatives" in html
    assert "/api/routines/${routineId}/replace-item" in html
    assert "method: 'PATCH'" in html
    assert "api.patch(" not in html
    assert "backdrop-filter" not in html
