from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import get_db
from app.main import app
from app.models import (
    EnvironmentContext,
    Ingredient,
    Product,
    ProductCategory,
    ProductIngredient,
    SkinAnalysis,
    SkinFeature,
    SkinProfile,
    User,
    UserProfile,
)
from app.seed import seed_database


def _make_temp_engine(db_path: Path):
    return create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})


def test_seed_database_fresh_and_idempotent(tmp_path):
    """Seeding a brand-new empty DB creates the full catalog, and re-running adds zero duplicates."""
    fresh_db = tmp_path / "fresh_seed.db"
    fresh_engine = _make_temp_engine(fresh_db)
    FreshSession = sessionmaker(autocommit=False, autoflush=False, bind=fresh_engine)

    try:
        # First run on completely empty database (no tables yet)
        seed_database(target_engine=fresh_engine, session_factory=FreshSession)

        db = FreshSession()
        try:
            first_counts = {
                "categories": db.query(ProductCategory).count(),
                "products": db.query(Product).count(),
                "ingredients": db.query(Ingredient).count(),
                "links": db.query(ProductIngredient).count(),
                "users": db.query(User).count(),
                "user_profiles": db.query(UserProfile).count(),
                "skin_profiles": db.query(SkinProfile).count(),
                "analyses": db.query(SkinAnalysis).count(),
                "features": db.query(SkinFeature).count(),
                "env_contexts": db.query(EnvironmentContext).count(),
            }
            assert first_counts == {
                "categories": 5,
                "products": 20,
                "ingredients": 18,
                "links": 51,
                "users": 1,
                "user_profiles": 1,
                "skin_profiles": 1,
                "analyses": 1,
                "features": 4,
                "env_contexts": 1,
            }

            # Every seeded product has a category and at least one ingredient link
            for prod in db.query(Product).all():
                assert prod.category is not None
                assert len(prod.product_ingredients) >= 1

            boj_cleanser = db.query(Product).filter(
                Product.name == "Beauty of Joseon Green Plum Refreshing Cleanser"
            ).first()
            assert boj_cleanser is not None
            assert [pi.ingredient.inci_name for pi in boj_cleanser.product_ingredients] == ["Glycerin"]
        finally:
            db.close()

        # Second run must remain completely idempotent
        seed_database(target_engine=fresh_engine, session_factory=FreshSession)

        db = FreshSession()
        try:
            second_counts = {
                "categories": db.query(ProductCategory).count(),
                "products": db.query(Product).count(),
                "ingredients": db.query(Ingredient).count(),
                "links": db.query(ProductIngredient).count(),
                "users": db.query(User).count(),
                "user_profiles": db.query(UserProfile).count(),
                "skin_profiles": db.query(SkinProfile).count(),
                "analyses": db.query(SkinAnalysis).count(),
                "features": db.query(SkinFeature).count(),
                "env_contexts": db.query(EnvironmentContext).count(),
            }
            assert second_counts == first_counts
        finally:
            db.close()
    finally:
        fresh_engine.dispose()


def test_product_detail_endpoint_returns_nested_product_and_ingredients(tmp_path):
    """GET /api/products/{id} returns {data: {product: {...}, ingredients: [...]}} matching the fixed modal."""
    detail_db = tmp_path / "product_detail.db"
    detail_engine = _make_temp_engine(detail_db)
    DetailSession = sessionmaker(autocommit=False, autoflush=False, bind=detail_engine)
    previous_override = app.dependency_overrides.get(get_db)

    def override_detail_db():
        session = DetailSession()
        try:
            yield session
        finally:
            session.close()

    try:
        seed_database(target_engine=detail_engine, session_factory=DetailSession)
        app.dependency_overrides[get_db] = override_detail_db
        client = TestClient(app)

        list_res = client.get("/api/products")
        assert list_res.status_code == 200, list_res.text
        products = list_res.json()["data"]
        assert len(products) == 20

        target = next(p for p in products if p["name"] == "CeraVe PM Facial Moisturizing Lotion")
        detail_res = client.get(f"/api/products/{target['id']}")
        assert detail_res.status_code == 200, detail_res.text

        body = detail_res.json()
        assert body["success"] is True
        detail = body["data"]

        # Verify nested ProductDetailDto shape (not flat top-level product fields)
        assert "product" in detail
        assert "ingredients" in detail
        assert "name" not in detail
        assert "brand" not in detail
        assert "price" not in detail

        prod = detail["product"]
        assert prod["id"] == target["id"]
        assert prod["name"] == "CeraVe PM Facial Moisturizing Lotion"
        assert prod["brand"] == "CeraVe"
        assert prod["categoryName"] == "Moisturizer"
        assert prod["skinTypeSuitability"] == "all"
        assert Decimal(str(prod["price"])) == Decimal("650")
        assert "ceramides" in prod["description"].lower()

        ings = detail["ingredients"]
        assert len(ings) == 4
        inci_names = {i["inciName"] for i in ings}
        assert inci_names == {"Ceramide NP", "Niacinamide", "Sodium Hyaluronate", "Glycerin"}
        for ing in ings:
            assert "ingredientId" in ing
            assert "commonName" in ing
            assert "functionDescription" in ing
            assert "comedogenicRating" in ing
            assert "irritancyRating" in ing
            assert "keyIngredient" in ing

        missing_res = client.get("/api/products/999999")
        assert missing_res.status_code == 404
    finally:
        if previous_override is not None:
            app.dependency_overrides[get_db] = previous_override
        else:
            app.dependency_overrides.pop(get_db, None)
        detail_engine.dispose()


def test_products_modal_js_reads_nested_product_payload():
    """Static contract check: static/products.html reads detail.product and detail.ingredients."""
    html_path = Path(__file__).resolve().parent.parent / "static" / "products.html"
    content = html_path.read_text(encoding="utf-8")

    start = content.index("async function inspectProduct(id)")
    end = content.index("function closeProductModal()")
    fn_body = content[start:end]

    assert "detail && detail.product ? detail.product : null" in fn_body
    assert "detail && (detail.ingredients || detail.product_ingredients)" in fn_body
    assert "p.name" in fn_body
    assert "p.brand" in fn_body
    assert "p.price" in fn_body
    assert "p.description" in fn_body
    assert "p.categoryName" in fn_body
    assert "p.skinTypeSuitability" in fn_body
    assert "i.inciName" in fn_body
    assert "i.functionDescription" in fn_body


def test_demo_baseline_uses_texture_and_migrates_legacy_pores_idempotently(tmp_path):
    """Demo baseline aligns 'pores' -> 'texture' to match live CV without affecting other users."""
    from app.longitudinal import evaluate_feature_comparison

    demo_db = tmp_path / "demo_texture_align.db"
    demo_engine = _make_temp_engine(demo_db)
    DemoSession = sessionmaker(autocommit=False, autoflush=False, bind=demo_engine)

    try:
        # 1. Fresh seed creates live-CV-aligned feature names (including 'texture', not 'pores')
        seed_database(target_engine=demo_engine, session_factory=DemoSession)

        db = DemoSession()
        try:
            demo_user = db.query(User).filter(User.email == "demo@derma.com").first()
            assert demo_user is not None
            demo_analysis = (
                db.query(SkinAnalysis)
                .filter(SkinAnalysis.user_id == demo_user.id)
                .first()
            )
            assert demo_analysis is not None
            names = {f.feature_name for f in demo_analysis.features}
            assert names == {"hydration", "oiliness", "redness", "texture"}

            # Verify live CV follow-up comparison produces exact 4 matched keys (no spurious 'pores')
            follow_up = SkinAnalysis(
                user_id=demo_user.id,
                image_file_path="uploads/in-memory",
                quality_score=Decimal("80.00"),
                detected_skin_type="oily",
                model_version="v1.0.0-classical-cv",
                is_follow_up=True,
                notes="enlarged_pores",
            )
            db.add(follow_up)
            db.flush()
            db.add_all([
                SkinFeature(skin_analysis_id=follow_up.id, feature_name="hydration", feature_value=Decimal("0.4500"), confidence=Decimal("0.8000")),
                SkinFeature(skin_analysis_id=follow_up.id, feature_name="oiliness", feature_value=Decimal("0.7000"), confidence=Decimal("0.8500")),
                SkinFeature(skin_analysis_id=follow_up.id, feature_name="redness", feature_value=Decimal("0.3000"), confidence=Decimal("0.8800")),
                SkinFeature(skin_analysis_id=follow_up.id, feature_name="texture", feature_value=Decimal("0.5500"), confidence=Decimal("0.8200")),
            ])
            db.commit()
            db.refresh(demo_analysis)
            db.refresh(follow_up)
            comp = evaluate_feature_comparison(demo_analysis, follow_up)
            assert {d["feature_name"] for d in comp["deltas"]} == {"hydration", "oiliness", "redness", "texture"}
            tex_delta = next(d for d in comp["deltas"] if d["feature_name"] == "texture")
            assert tex_delta["baseline_value"] == 0.65
            assert tex_delta["current_value"] == 0.55
            assert tex_delta["delta"] == -0.1

            # 2. Simulate a legacy seeded demo baseline ('pores') + another user's custom 'pores' feature
            tex_feat = (
                db.query(SkinFeature)
                .filter(
                    SkinFeature.skin_analysis_id == demo_analysis.id,
                    SkinFeature.feature_name == "texture",
                )
                .first()
            )
            tex_feat.feature_name = "pores"

            other_user = User(
                email="other_pores@test.com",
                password_hash="hash",
                full_name="Other User",
                role="ROLE_USER",
                is_active=True,
            )
            db.add(other_user)
            db.flush()
            other_analysis = SkinAnalysis(
                user_id=other_user.id,
                image_file_path="uploads/other.jpg",
                quality_score=Decimal("82.00"),
                detected_skin_type="normal",
                model_version="v1.0.0-classical-cv",
                is_follow_up=False,
                notes="Custom user record",
            )
            db.add(other_analysis)
            db.flush()
            db.add(SkinFeature(
                skin_analysis_id=other_analysis.id,
                feature_name="pores",
                feature_value=Decimal("0.4000"),
                confidence=Decimal("0.9000"),
            ))
            db.commit()
            other_analysis_id = other_analysis.id
            demo_analysis_id = demo_analysis.id
        finally:
            db.close()

        # Re-run seed_database() twice -> migrates ONLY demo baseline and remains idempotent
        seed_database(target_engine=demo_engine, session_factory=DemoSession)
        seed_database(target_engine=demo_engine, session_factory=DemoSession)

        db = DemoSession()
        try:
            demo_feats = db.query(SkinFeature).filter(SkinFeature.skin_analysis_id == demo_analysis_id).all()
            assert len(demo_feats) == 4
            assert {f.feature_name for f in demo_feats} == {"hydration", "oiliness", "redness", "texture"}
            migrated_tex = next(f for f in demo_feats if f.feature_name == "texture")
            assert migrated_tex.feature_value == Decimal("0.6500")
            assert migrated_tex.confidence == Decimal("0.9200")

            # Other user's record MUST remain untouched
            other_feats = db.query(SkinFeature).filter(SkinFeature.skin_analysis_id == other_analysis_id).all()
            assert [(f.feature_name, f.feature_value) for f in other_feats] == [("pores", Decimal("0.4000"))]
        finally:
            db.close()
    finally:
        demo_engine.dispose()
