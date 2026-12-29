from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models import (
    Recommendation,
    RecommendationItem,
    Routine,
    RoutineItem,
    UsageLog,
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
    db.query(UsageLog).filter(UsageLog.user_id == user_id).delete(synchronize_session=False)
    routine_ids = [r.id for r in db.query(Routine).filter(Routine.user_id == user_id).all()]
    if routine_ids:
        db.query(RoutineItem).filter(RoutineItem.routine_id.in_(routine_ids)).delete(synchronize_session=False)
        db.query(Routine).filter(Routine.id.in_(routine_ids)).delete(synchronize_session=False)
    rec_ids = [r.id for r in db.query(Recommendation).filter(Recommendation.user_id == user_id).all()]
    if rec_ids:
        db.query(RecommendationItem).filter(RecommendationItem.recommendation_id.in_(rec_ids)).delete(synchronize_session=False)
        db.query(Recommendation).filter(Recommendation.id.in_(rec_ids)).delete(synchronize_session=False)
    db.commit()


def test_saved_routines_endpoints_require_auth():
    anon = TestClient(app)
    assert anon.post("/api/routines", json={"routineType": "AM"}).status_code == 401
    assert anon.get("/api/routines").status_code == 401
    assert anon.get("/api/routines/1").status_code == 401
    assert anon.delete("/api/routines/1").status_code == 401
    assert anon.post("/api/routines/1/log-used", json={}).status_code == 401


def test_save_list_log_used_and_prevent_duplicates(client):
    headers, user_id = _register_and_headers(
        "routine_flow@test.com", "Password123!", "Routine Flow User"
    )
    db = TestingSessionLocal()
    try:
        gen_res = client.post("/api/recommendations/generate", headers=headers, json={})
        assert gen_res.status_code in (200, 201), gen_res.text
        rec_data = gen_res.json()["data"]
        am_expected_ids = [s["product"]["id"] for s in rec_data["amRoutine"]["steps"]]
        pm_expected_ids = [s["product"]["id"] for s in rec_data["pmRoutine"]["steps"]]
        assert len(am_expected_ids) >= 1
        assert len(pm_expected_ids) >= 1

        # Save AM and PM routines from current recommendation
        save_am = client.post("/api/routines", headers=headers, json={"routineType": "AM"})
        assert save_am.status_code == 201, save_am.text
        am_routine = save_am.json()["data"]
        assert am_routine["routineType"] == "AM"
        assert [i["productId"] for i in am_routine["items"]] == am_expected_ids

        save_pm = client.post("/api/routines", headers=headers, json={
            "routineType": "PM",
            "name": "My Night Repair",
        })
        assert save_pm.status_code == 201, save_pm.text
        pm_routine = save_pm.json()["data"]
        assert pm_routine["routineType"] == "PM"
        assert pm_routine["name"] == "My Night Repair"
        assert [i["productId"] for i in pm_routine["items"]] == pm_expected_ids

        # List saved routines (newest first)
        list_res = client.get("/api/routines", headers=headers)
        assert list_res.status_code == 200, list_res.text
        listed = list_res.json()["data"]
        assert [r["id"] for r in listed] == [pm_routine["id"], am_routine["id"]]

        # Verify persisted in existing Routine / RoutineItem tables
        assert db.query(Routine).filter(Routine.user_id == user_id).count() == 2
        assert db.query(RoutineItem).filter(RoutineItem.routine_id == am_routine["id"]).count() == len(am_expected_ids)

        # One-click log AM routine for 2026-12-21
        log_day = "2026-12-21"
        log1 = client.post(f"/api/routines/{am_routine['id']}/log-used", headers=headers, json={
            "logDate": log_day,
            "timeOfDay": "AM",
        })
        assert log1.status_code == 200, log1.text
        l1_data = log1.json()["data"]
        assert l1_data["loggedCount"] == len(am_expected_ids)
        assert l1_data["skippedCount"] == 0
        assert l1_data["alreadyLogged"] is False

        # Repeat click / retry for same user + routine + date + slot -> 0 duplicates created
        log2 = client.post(f"/api/routines/{am_routine['id']}/log-used", headers=headers, json={
            "logDate": log_day,
            "timeOfDay": "AM",
        })
        assert log2.status_code == 200, log2.text
        l2_body = log2.json()
        l2_data = l2_body["data"]
        assert l2_data["loggedCount"] == 0
        assert l2_data["skippedCount"] == len(am_expected_ids)
        assert l2_data["alreadyLogged"] is True
        assert "already logged" in l2_body["message"].lower()

        total_am_logs = db.query(UsageLog).filter(
            UsageLog.user_id == user_id,
            UsageLog.routine_id == am_routine["id"],
            UsageLog.log_date == date(2026, 12, 21),
            UsageLog.time_of_day == "AM",
        ).count()
        assert total_am_logs == len(am_expected_ids)

        # Different date logs cleanly again
        log_next_day = client.post(f"/api/routines/{am_routine['id']}/log-used", headers=headers, json={
            "logDate": "2026-12-22",
            "timeOfDay": "AM",
        })
        assert log_next_day.status_code == 200
        assert log_next_day.json()["data"]["loggedCount"] == len(am_expected_ids)

        # Existing /api/usage/history reflects logged products
        hist = client.get("/api/usage/history", headers=headers)
        assert hist.status_code == 200
        assert len(hist.json()["data"]) == len(am_expected_ids) * 2

        # Deleting saved routine keeps UsageLog history intact (routine_id -> NULL)
        del_res = client.delete(f"/api/routines/{am_routine['id']}", headers=headers)
        assert del_res.status_code == 200
        db.expire_all()
        assert db.query(Routine).filter(Routine.id == am_routine["id"]).count() == 0
        assert db.query(UsageLog).filter(UsageLog.user_id == user_id).count() == len(am_expected_ids) * 2
    finally:
        _cleanup_user(db, user_id)
        db.close()


def test_saved_routines_cross_user_isolation(client):
    headers_a, user_a_id = _register_and_headers(
        "routine_iso_a@test.com", "Password123!", "Routine Iso A"
    )
    headers_b, user_b_id = _register_and_headers(
        "routine_iso_b@test.com", "Password123!", "Routine Iso B"
    )
    db = TestingSessionLocal()
    try:
        gen_a = client.post("/api/recommendations/generate", headers=headers_a, json={})
        assert gen_a.status_code in (200, 201)
        rec_a_id = gen_a.json()["data"]["id"]

        save_a = client.post("/api/routines", headers=headers_a, json={"routineType": "AM"})
        assert save_a.status_code == 201
        routine_a_id = save_a.json()["data"]["id"]

        # User B cannot see User A's routine in list
        list_b = client.get("/api/routines", headers=headers_b)
        assert list_b.status_code == 200
        assert list_b.json()["data"] == []

        # User B cannot get, delete, or log User A's routine, nor save from User A's recommendation
        assert client.get(f"/api/routines/{routine_a_id}", headers=headers_b).status_code == 403
        assert client.delete(f"/api/routines/{routine_a_id}", headers=headers_b).status_code == 403
        assert client.post(f"/api/routines/{routine_a_id}/log-used", headers=headers_b, json={}).status_code == 403
        assert client.post("/api/routines", headers=headers_b, json={
            "routineType": "AM",
            "recommendationId": rec_a_id,
        }).status_code == 403

        # User A's routine and usage logs remain untouched
        assert db.query(Routine).filter(Routine.id == routine_a_id).count() == 1
        assert db.query(UsageLog).filter(UsageLog.user_id == user_b_id).count() == 0
    finally:
        _cleanup_user(db, user_a_id)
        _cleanup_user(db, user_b_id)
        db.close()


def test_saved_routines_empty_handling(client):
    headers, user_id = _register_and_headers(
        "routine_empty@test.com", "Password123!", "Routine Empty User"
    )
    db = TestingSessionLocal()
    try:
        # No active recommendation yet -> clear 400 error
        no_rec = client.post("/api/routines", headers=headers, json={"routineType": "AM"})
        assert no_rec.status_code == 400

        # Empty productIds -> rejected cleanly, no empty routine created
        empty_ids = client.post("/api/routines", headers=headers, json={
            "routineType": "AM",
            "productIds": [],
        })
        assert empty_ids.status_code == 400
        assert db.query(Routine).filter(Routine.user_id == user_id).count() == 0

        # Invalid routineType -> 400
        bad_slot = client.post("/api/routines", headers=headers, json={"routineType": "NOON"})
        assert bad_slot.status_code == 400

        # Empty saved routine row in DB cannot be logged
        empty_routine = Routine(user_id=user_id, name="Empty", routine_type="AM", is_active=True)
        db.add(empty_routine)
        db.commit()
        db.refresh(empty_routine)

        log_empty = client.post(f"/api/routines/{empty_routine.id}/log-used", headers=headers, json={})
        assert log_empty.status_code == 400
        assert "no products" in log_empty.json()["detail"].lower()
    finally:
        _cleanup_user(db, user_id)
        db.close()


def test_recommendations_html_saved_routine_ui_wiring():
    html_path = Path(__file__).resolve().parent.parent / "static" / "recommendations.html"
    content = html_path.read_text(encoding="utf-8")

    for marker in (
        'id="saveAmRoutineBtn"',
        'id="savePmRoutineBtn"',
        'id="savedRoutinesSection"',
        'id="savedRoutineAlert"',
        'id="savedRoutinesList"',
        "async function saveCurrentRoutine(slot)",
        "async function loadSavedRoutines()",
        "async function logRoutineUsed(routineId, slot)",
        "async function deleteSavedRoutine(routineId)",
        "/api/routines",
        "/log-used",
        "escapeHtml(r.name",
    ):
        assert marker in content, f"Missing marker: {marker}"
