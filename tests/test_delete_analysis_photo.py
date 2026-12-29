from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.db import Base, get_db
from app.main import app
from app.models import (
    ProgressRecord,
    Recommendation,
    RecommendationItem,
    SkinAnalysis,
    SkinFeature,
    User,
    ProductCategory,
    Product,
)


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def _setup_db(tmp_path):
    db_path = tmp_path / "delete_photo.db"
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


def _seed_users_and_analysis(db, image_path: str):
    u1 = User(email="photo_owner@test.com", password_hash=hash_password("pw"), full_name="Owner", role="ROLE_USER", is_active=True)
    u2 = User(email="photo_other@test.com", password_hash=hash_password("pw"), full_name="Other", role="ROLE_USER", is_active=True)
    cat = ProductCategory(name="Cleanser", step_order=1)
    db.add_all([u1, u2, cat])
    db.flush()

    prod = Product(name="Safe Cleanser", brand="Brand", category_id=cat.id, price=Decimal("400"), skin_type_suitability="all")
    db.add(prod)
    db.flush()

    a1 = SkinAnalysis(
        user_id=u1.id,
        image_file_path=image_path,
        quality_score=Decimal("87.50"),
        detected_skin_type="oily",
        notes="acne",
        created_at=datetime.now(timezone.utc),
    )
    a2 = SkinAnalysis(
        user_id=u1.id,
        image_file_path="uploads/in-memory",
        quality_score=Decimal("89.00"),
        detected_skin_type="oily",
        notes="acne",
        is_follow_up=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add_all([a1, a2])
    db.flush()

    db.add_all([
        SkinFeature(skin_analysis_id=a1.id, feature_name="hydration", feature_value=Decimal("0.4200"), confidence=Decimal("0.9000")),
        SkinFeature(skin_analysis_id=a1.id, feature_name="oiliness", feature_value=Decimal("0.7200"), confidence=Decimal("0.8800")),
        SkinFeature(skin_analysis_id=a2.id, feature_name="hydration", feature_value=Decimal("0.5500"), confidence=Decimal("0.9100")),
        SkinFeature(skin_analysis_id=a2.id, feature_name="oiliness", feature_value=Decimal("0.6000"), confidence=Decimal("0.8900")),
    ])

    prog = ProgressRecord(
        user_id=u1.id,
        previous_analysis_id=a1.id,
        current_analysis_id=a2.id,
        feature_deltas_json="[]",
        days_elapsed=1,
        overall_progress_status="improved",
    )
    rec = Recommendation(user_id=u1.id, skin_analysis_id=a1.id, routine_type="AM_PM", status="ACTIVE")
    db.add_all([prog, rec])
    db.flush()
    db.add(RecommendationItem(
        recommendation_id=rec.id,
        product_id=prod.id,
        rank_order=1,
        match_score=Decimal("75.00"),
        safety_status="SAFE",
        match_reason="Test",
        supporting_factors="Test",
    ))
    db.commit()

    return {
        "u1_token": create_access_token(u1.email),
        "u2_token": create_access_token(u2.email),
        "a1_id": a1.id,
        "a2_id": a2.id,
        "prog_id": prog.id,
        "rec_id": rec.id,
    }


def test_delete_analysis_photo_removes_file_and_preserves_metrics(tmp_path, monkeypatch):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    photo_file = upload_dir / "user1_face.jpg"
    photo_file.write_bytes(b"fake-jpeg-bytes")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))

    engine, Session, prev = _setup_db(tmp_path)
    try:
        db = Session()
        try:
            fx = _seed_users_and_analysis(db, "uploads/user1_face.jpg")
        finally:
            db.close()

        client = TestClient(app)

        # Requires auth
        assert client.delete(f"/api/analyses/{fx['a1_id']}/photo").status_code == 401

        # Cross-user delete must be rejected without touching the file
        cross = client.delete(
            f"/api/analyses/{fx['a1_id']}/photo",
            headers={"Authorization": f"Bearer {fx['u2_token']}"},
        )
        assert cross.status_code == 403
        assert photo_file.exists()

        # Before deletion, history reports photoStatus == "stored"
        hist_before = client.get("/api/analyses/history", headers={"Authorization": f"Bearer {fx['u1_token']}"})
        assert hist_before.status_code == 200
        item_before = next(x for x in hist_before.json()["data"] if x["id"] == fx["a1_id"])
        assert item_before["hasPhoto"] is True
        assert item_before["photoStatus"] == "stored"

        # Owner deletes photo
        res = client.delete(
            f"/api/analyses/{fx['a1_id']}/photo",
            headers={"Authorization": f"Bearer {fx['u1_token']}"},
        )
        assert res.status_code == 200, res.text
        data = res.json()["data"]
        assert data["status"] == "deleted"
        assert data["fileDeleted"] is True
        assert data["pathCleared"] is True
        assert data["metricsPreserved"] is True
        assert data["progressPreserved"] is True
        assert data["recommendationsPreserved"] is True
        assert not photo_file.exists()

        # Repeat deletion reports already_cleared cleanly
        again = client.delete(
            f"/api/analyses/{fx['a1_id']}/photo",
            headers={"Authorization": f"Bearer {fx['u1_token']}"},
        )
        assert again.status_code == 200
        assert again.json()["data"]["status"] == "already_cleared"
        assert again.json()["data"]["fileDeleted"] is False

        # Stored path cleared, metrics/progress/recommendations ALL preserved
        db = Session()
        try:
            a1 = db.query(SkinAnalysis).filter(SkinAnalysis.id == fx["a1_id"]).first()
            assert a1 is not None
            assert a1.image_file_path == ""
            assert float(a1.quality_score) == 87.5
            assert len(a1.features) == 2
            assert db.query(ProgressRecord).filter(ProgressRecord.id == fx["prog_id"]).first() is not None
            assert db.query(Recommendation).filter(Recommendation.id == fx["rec_id"]).first() is not None
        finally:
            db.close()

        # Progress API still computes longitudinal deltas cleanly
        prog_res = client.get("/api/progress", headers={"Authorization": f"Bearer {fx['u1_token']}"})
        assert prog_res.status_code == 200
        assert prog_res.json()["data"]["analysisCount"] == 2
        assert len(prog_res.json()["data"]["deltas"]) >= 2
    finally:
        _teardown_db(engine, prev)


def test_delete_analysis_photo_handles_missing_and_in_memory_safely(tmp_path, monkeypatch):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))

    engine, Session, prev = _setup_db(tmp_path)
    try:
        db = Session()
        try:
            fx = _seed_users_and_analysis(db, "uploads/already_gone.jpg")
        finally:
            db.close()

        client = TestClient(app)

        # Missing file on disk -> clears path safely, returns clear status
        res_missing = client.delete(
            f"/api/analyses/{fx['a1_id']}/photo",
            headers={"Authorization": f"Bearer {fx['u1_token']}"},
        )
        assert res_missing.status_code == 200, res_missing.text
        assert res_missing.json()["data"]["status"] == "missing"
        assert res_missing.json()["data"]["fileDeleted"] is False
        assert res_missing.json()["data"]["pathCleared"] is True
        assert "missing" in res_missing.json()["message"].lower()

        # In-memory analysis -> clears sentinel path safely, no file deleted
        res_mem = client.delete(
            f"/api/analyses/{fx['a2_id']}/photo",
            headers={"Authorization": f"Bearer {fx['u1_token']}"},
        )
        assert res_mem.status_code == 200, res_mem.text
        assert res_mem.json()["data"]["status"] == "in_memory_only"
        assert res_mem.json()["data"]["fileDeleted"] is False
        assert res_mem.json()["data"]["pathCleared"] is True
    finally:
        _teardown_db(engine, prev)


def test_delete_analysis_photo_blocks_path_traversal_and_outside_files(tmp_path, monkeypatch):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("DO_NOT_DELETE", encoding="utf-8")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))

    engine, Session, prev = _setup_db(tmp_path)
    try:
        db = Session()
        try:
            fx_rel = _seed_users_and_analysis(db, "uploads/../secret.txt")
            a_abs = SkinAnalysis(
                user_id=db.query(User).filter(User.email == "photo_owner@test.com").first().id,
                image_file_path=str(secret_file),
                quality_score=Decimal("80.00"),
                detected_skin_type="normal",
            )
            db.add(a_abs)
            db.commit()
            abs_id = a_abs.id
        finally:
            db.close()

        client = TestClient(app)

        # Relative traversal rejected (400), outside file untouched
        r_rel = client.delete(
            f"/api/analyses/{fx_rel['a1_id']}/photo",
            headers={"Authorization": f"Bearer {fx_rel['u1_token']}"},
        )
        assert r_rel.status_code == 400
        assert secret_file.exists()

        # Absolute outside path rejected (400), outside file untouched
        r_abs = client.delete(
            f"/api/analyses/{abs_id}/photo",
            headers={"Authorization": f"Bearer {fx_rel['u1_token']}"},
        )
        assert r_abs.status_code == 400
        assert secret_file.exists()

        # Confirm stored unsafe path was NOT cleared silently
        db = Session()
        try:
            row = db.query(SkinAnalysis).filter(SkinAnalysis.id == fx_rel["a1_id"]).first()
            assert row.image_file_path == "uploads/../secret.txt"
        finally:
            db.close()
    finally:
        _teardown_db(engine, prev)


def test_dashboard_delete_photo_confirmation_and_refresh_wiring():
    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    assert "async function deleteAnalysisPhoto(analysisId, photoStatus)" in html
    assert "window.confirm(" in html
    assert "api.delete(`/api/analyses/${analysisId}/photo`)" in html
    assert "await loadProgress();" in html
    assert "Delete Photo" in html
    assert "backdrop-filter" not in html
