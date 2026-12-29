from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.db import Base, get_db
from app.main import app
from app.models import (
    EmailOTP,
    EnvironmentContext,
    Feedback,
    Ingredient,
    IngredientRestriction,
    Product,
    ProductCategory,
    Routine,
    RoutineItem,
    SkinAnalysis,
    SkinFeature,
    SkinProfile,
    UsageLog,
    User,
    UserProfile,
)


PROFILE_HTML = Path(__file__).resolve().parent.parent / "static" / "profile.html"


def _setup_db(tmp_path):
    db_path = tmp_path / "account_delete_test.db"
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


def _teardown_db(engine, prev_override):
    if prev_override is not None:
        app.dependency_overrides[get_db] = prev_override
    else:
        app.dependency_overrides.pop(get_db, None)
    engine.dispose()


def _auth_headers(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.email)}"}


def _create_synthetic_user(db, email: str, password: str = "SafePass!123", provider: str = "local") -> User:
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name="Synthetic Test User",
        auth_provider=provider,
        role="ROLE_USER",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_delete_account_requires_authentication(tmp_path):
    engine, _, prev = _setup_db(tmp_path)
    try:
        client = TestClient(app)
        res = client.request(
            "DELETE",
            "/api/auth/account",
            json={"confirmationText": "DELETE", "confirmEmail": "nobody@example.com", "currentPassword": "x"},
        )
        assert res.status_code == 401
    finally:
        _teardown_db(engine, prev)


def test_delete_account_rejects_bad_confirmation_email_and_password(tmp_path):
    engine, Session, prev = _setup_db(tmp_path)
    try:
        db = Session()
        user = _create_synthetic_user(db, "del_guard@example.com", password="CorrectPassword!1")
        user_id = user.id
        headers = _auth_headers(user)
        db.close()

        client = TestClient(app)
        r1 = client.request(
            "DELETE",
            "/api/auth/account",
            headers=headers,
            json={"confirmationText": "delete", "confirmEmail": "del_guard@example.com", "currentPassword": "CorrectPassword!1"},
        )
        assert r1.status_code == 400

        r2 = client.request(
            "DELETE",
            "/api/auth/account",
            headers=headers,
            json={"confirmationText": "DELETE", "confirmEmail": "other@example.com", "currentPassword": "CorrectPassword!1"},
        )
        assert r2.status_code == 400

        r3 = client.request(
            "DELETE",
            "/api/auth/account",
            headers=headers,
            json={"confirmationText": "DELETE", "confirmEmail": "del_guard@example.com", "currentPassword": "WrongPassword!"},
        )
        assert r3.status_code == 403

        r4 = client.request(
            "DELETE",
            "/api/auth/account",
            headers=headers,
            json={"confirmationText": "DELETE", "confirmEmail": "del_guard@example.com"},
        )
        assert r4.status_code == 403

        db = Session()
        assert db.query(User).filter(User.id == user_id).first() is not None
        db.close()
    finally:
        _teardown_db(engine, prev)


def test_delete_account_cleans_only_owner_data_and_photos_safely(tmp_path, monkeypatch):
    engine, Session, prev = _setup_db(tmp_path)
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    outside_file = tmp_path / "outside_secret.txt"
    outside_file.write_text("do-not-delete", encoding="utf-8")

    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))

    owner_photo = upload_dir / "owner_face.jpg"
    owner_photo.write_bytes(b"fake-owner-image")
    other_photo = upload_dir / "other_face.jpg"
    other_photo.write_bytes(b"fake-other-image")

    try:
        db = Session()
        cat = ProductCategory(name="Cleanser", step_order=1)
        ing = Ingredient(inci_name="Glycerin", common_name="Glycerin", comedogenic_rating=0, irritancy_rating=0)
        db.add_all([cat, ing])
        db.flush()
        prod = Product(name="Shared Cleanser", brand="Brand", category_id=cat.id, price=Decimal("450.00"), skin_type_suitability="all")
        db.add(prod)
        db.commit()

        owner = _create_synthetic_user(db, "del_owner@example.com", password="OwnerPassword!1")
        other = _create_synthetic_user(db, "del_other@example.com", password="OtherPassword!1")
        owner_id, other_id = owner.id, other.id

        db.add(UserProfile(user_id=owner_id, age=24, budget_level="MEDIUM", location_city="Chennai"))
        db.add(SkinProfile(user_id=owner_id, self_reported_skin_type="oily"))
        db.add(IngredientRestriction(user_id=owner_id, ingredient_id=ing.id, reason="Test"))
        db.add(EnvironmentContext(user_id=owner_id, temperature=Decimal("30.0"), humidity=Decimal("70.0"), air_quality_index=55))
        db.add(UsageLog(user_id=owner_id, product_id=prod.id, log_date=date.today(), time_of_day="AM"))
        db.add(Feedback(user_id=owner_id, product_id=prod.id, rating=4, effect_observed="improved"))
        db.add(EmailOTP(
            email="del_owner@example.com",
            purpose="email_auth",
            otp_hash="hash",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            resend_available_at=datetime.now(timezone.utc),
        ))
        r = Routine(user_id=owner_id, name="Owner AM", routine_type="AM")
        db.add(r)
        db.flush()
        db.add(RoutineItem(routine_id=r.id, product_id=prod.id, order_index=1))

        a_owner = SkinAnalysis(user_id=owner_id, image_file_path="uploads/owner_face.jpg", quality_score=Decimal("82.0"), detected_skin_type="oily")
        a_traversal = SkinAnalysis(user_id=owner_id, image_file_path="../outside_secret.txt", quality_score=Decimal("60.0"), detected_skin_type="oily")
        a_other = SkinAnalysis(user_id=other_id, image_file_path="uploads/other_face.jpg", quality_score=Decimal("85.0"), detected_skin_type="normal")
        db.add_all([a_owner, a_traversal, a_other])
        db.flush()
        db.add(SkinFeature(skin_analysis_id=a_owner.id, feature_name="hydration", feature_value=Decimal("0.60"), confidence=Decimal("0.85")))
        db.commit()

        owner_headers = _auth_headers(owner)
        db.close()

        client = TestClient(app)
        res = client.request(
            "DELETE",
            "/api/auth/account",
            headers=owner_headers,
            json={"confirmationText": "DELETE", "confirmEmail": "DEL_OWNER@example.com", "currentPassword": "OwnerPassword!1"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert body["deletedPhotosCount"] == 1
        assert body["skippedPhotosCount"] == 1

        # Verify owner files/records deleted, traversal & other user preserved, catalogue preserved
        assert not owner_photo.exists()
        assert outside_file.exists()
        assert other_photo.exists()

        db = Session()
        assert db.query(User).filter(User.id == owner_id).first() is None
        assert db.query(UserProfile).filter(UserProfile.user_id == owner_id).first() is None
        assert db.query(SkinProfile).filter(SkinProfile.user_id == owner_id).first() is None
        assert db.query(SkinAnalysis).filter(SkinAnalysis.user_id == owner_id).count() == 0
        assert db.query(UsageLog).filter(UsageLog.user_id == owner_id).count() == 0
        assert db.query(Feedback).filter(Feedback.user_id == owner_id).count() == 0
        assert db.query(Routine).filter(Routine.user_id == owner_id).count() == 0
        assert db.query(EmailOTP).filter(EmailOTP.email == "del_owner@example.com").count() == 0

        # Other user untouched
        assert db.query(User).filter(User.id == other_id).first() is not None
        assert db.query(SkinAnalysis).filter(SkinAnalysis.user_id == other_id).count() == 1

        # Shared catalogue untouched
        assert db.query(ProductCategory).count() == 1
        assert db.query(Product).count() == 1
        assert db.query(Ingredient).count() == 1
        db.close()
    finally:
        _teardown_db(engine, prev)


def test_profile_html_account_deletion_ui_wiring():
    html = PROFILE_HTML.read_text(encoding="utf-8")
    assert 'id="delete-account-card"' in html
    assert 'id="delete-account-form"' in html
    assert 'id="delete-confirm-email"' in html
    assert 'id="delete-current-password"' in html
    assert 'id="delete-confirm-text"' in html
    assert 'id="delete-account-btn"' in html
    assert "api.delete('/api/auth/account'" in html
    assert "window.confirm(" in html
