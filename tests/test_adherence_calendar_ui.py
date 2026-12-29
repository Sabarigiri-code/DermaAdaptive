import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token, hash_password
from app.db import Base, get_db
from app.main import app
from app.models import Product, ProductCategory, UsageLog, User
from datetime import date


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def _make_temp_session(tmp_path):
    db_path = tmp_path / "adherence_test.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine, Session


def test_adherence_calendar_markup_and_honest_disclaimer():
    """Verify Dashboard includes the 7-day calendar, summary tiles, honest disclaimer, and local date default."""
    html = DASHBOARD_HTML.read_text(encoding="utf-8")

    assert 'id="adherence-calendar-section"' in html
    assert 'id="adherence-am-days"' in html
    assert 'id="adherence-pm-days"' in html
    assert 'id="adherence-total-days"' in html
    assert 'id="adherence-calendar-grid"' in html
    assert 'id="adherence-empty-state"' in html
    assert "Days with AM Logged" in html
    assert "Days with PM Logged" in html
    assert "Total Routine-Use Days" in html
    assert "does not verify or prove actual product application" in html
    assert "backdrop-filter" not in html

    # Default usage-date must use local calendar date, not UTC toISOString()
    assert "document.getElementById('usage-date').value = formatLocalDateKey(new Date());" in html
    assert "new Date().toISOString().split('T')[0]" not in html


def test_adherence_calendar_date_grouping_counts_and_empty_states():
    """Verify local date grouping (no UTC shift), AM/PM counts, missing slots, and empty/older-only states."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not available in environment")

    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    format_fn = re.search(
        r"(function formatLocalDateKey\(dateObj\)\s*\{[\s\S]*?\n    \})",
        html,
    )
    helpers = re.search(
        r"(function normalizeLogDateKey\(rawValue\)[\s\S]*?return summary;\n    \})",
        html,
    )
    assert format_fn is not None and helpers is not None

    script_src = f"{format_fn.group(1)}\n{helpers.group(1)}"
    node_code = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function makeEl() {
  return { innerHTML: '', textContent: '', style: { display: '' } };
}

const elements = {
  'adherence-calendar-grid': makeEl(),
  'adherence-am-days': makeEl(),
  'adherence-pm-days': makeEl(),
  'adherence-total-days': makeEl(),
  'adherence-range-label': makeEl(),
  'adherence-empty-state': makeEl(),
};

const ctx = {
  document: { getElementById(id) { return elements[id] || null; } },
  escapeHtml,
  parseApiDate(value) { return new Date(value); },
  Date, Map, Array, String, Number, Math, RegExp,
};
vm.createContext(ctx);
vm.runInContext(%s, ctx);

// Fixed local reference date: 2026-12-21 00:30 local (critical midnight boundary)
const ref = new Date(2026, 11, 21, 0, 30, 0);

// 1. Empty state
const empty = ctx.renderAdherenceCalendar([], ref);
assert.equal(empty.days.length, 7);
assert.equal(empty.days[0].dateKey, '2026-12-15');
assert.equal(empty.days[6].dateKey, '2026-12-21');
assert.equal(empty.days[6].isToday, true);
assert.equal(empty.amDays, 0);
assert.equal(empty.pmDays, 0);
assert.equal(empty.routineUseDays, 0);
assert.equal(empty.isEmpty, true);
assert.equal(elements['adherence-am-days'].textContent, '0 / 7');
assert.equal(elements['adherence-pm-days'].textContent, '0 / 7');
assert.equal(elements['adherence-total-days'].textContent, '0 / 7');
assert.match(elements['adherence-empty-state'].textContent, /No usage logs recorded yet/i);
assert.equal(elements['adherence-empty-state'].style.display, 'block');

// 2. Older logs only (outside the 7-day local window)
const older = ctx.renderAdherenceCalendar([
  { logDate: '2026-12-14', timeOfDay: 'AM' },
], ref);
assert.equal(older.routineUseDays, 0);
assert.equal(older.hasOlderLogsOnly, true);
assert.match(elements['adherence-empty-state'].textContent, /last 7 local days/i);

// 3. Mixed AM/PM, multiple products same day, case-insensitivity, missing slot, pure date preservation
const sampleLogs = [
  { logDate: '2026-12-21', timeOfDay: 'AM' },
  { logDate: '2026-12-21', timeOfDay: 'am' }, // same day AM logged twice -> still 1 AM day
  { logDate: '2026-12-21', timeOfDay: 'PM' },
  { logDate: '2026-12-20', timeOfDay: 'PM' },
  { logDate: '2026-12-18', timeOfDay: '' },   // missing AM/PM slot -> routine-use day only
  { logDate: '2026-12-15', timeOfDay: 'AM' }, // exact start of 7-day window
  { logDate: '2026-12-14', timeOfDay: 'PM' }, // excluded (day -7)
];
const populated = ctx.renderAdherenceCalendar(sampleLogs, ref);
assert.equal(populated.amDays, 2);           // Dec 15, Dec 21
assert.equal(populated.pmDays, 2);           // Dec 20, Dec 21
assert.equal(populated.bothDays, 1);         // Dec 21
assert.equal(populated.routineUseDays, 4);   // Dec 15, Dec 18, Dec 20, Dec 21
assert.equal(populated.missingSlotLogs, 1);  // Dec 18
assert.equal(populated.totalLogsInWindow, 6);
assert.equal(populated.mayBeTruncated, false);

const dec21 = populated.days.find((d) => d.dateKey === '2026-12-21');
assert.equal(dec21.amCount, 2);
assert.equal(dec21.pmCount, 1);
const dec18 = populated.days.find((d) => d.dateKey === '2026-12-18');
assert.equal(dec18.amLogged, false);
assert.equal(dec18.pmLogged, false);
assert.equal(dec18.hasMissingSlotData, true);
assert.equal(elements['adherence-am-days'].textContent, '2 / 7');
assert.equal(elements['adherence-pm-days'].textContent, '2 / 7');
assert.equal(elements['adherence-total-days'].textContent, '4 / 7');
assert.match(elements['adherence-calendar-grid'].innerHTML, /Slot missing \(1\)/);
assert.match(elements['adherence-empty-state'].textContent, /missing a valid AM\/PM slot/i);

// 4. Local-timezone pure YYYY-MM-DD key stays verbatim regardless of UTC offset
assert.equal(ctx.normalizeLogDateKey('2026-12-21'), '2026-12-21');
assert.equal(ctx.normalizeLogDateKey('2026-12-21T00:05:00'), ctx.formatLocalDateKey(new Date('2026-12-21T00:05:00')));
assert.equal(ctx.normalizeLogDateKey(''), null);

console.log('ADHERENCE_CALENDAR_OK');
""" % json.dumps(script_src)

    env_script = subprocess.run([node, "-e", node_code], capture_output=True, text=True, check=False)
    assert env_script.returncode == 0, f"stdout={env_script.stdout}\nstderr={env_script.stderr}"
    assert "ADHERENCE_CALENDAR_OK" in env_script.stdout


def test_usage_history_endpoint_isolates_authenticated_user(tmp_path):
    """Verify GET /api/usage/history returns only the authenticated user's own usage logs."""
    engine, Session = _make_temp_session(tmp_path)
    prev_override = app.dependency_overrides.get(get_db)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    try:
        db = Session()
        try:
            cat = ProductCategory(name="Cleanser")
            db.add(cat)
            db.flush()
            prod = Product(
                name="Test Cleanser",
                brand="TestBrand",
                category_id=cat.id,
                price=500,
                skin_type_suitability="all",
            )
            db.add(prod)
            u1 = User(email="adherence1@test.com", password_hash=hash_password("pass123"), full_name="User One", role="ROLE_USER", is_active=True)
            u2 = User(email="adherence2@test.com", password_hash=hash_password("pass123"), full_name="User Two", role="ROLE_USER", is_active=True)
            db.add_all([u1, u2])
            db.flush()
            db.add_all([
                UsageLog(user_id=u1.id, product_id=prod.id, log_date=date(2026, 12, 21), time_of_day="AM"),
                UsageLog(user_id=u2.id, product_id=prod.id, log_date=date(2026, 12, 21), time_of_day="PM"),
            ])
            db.commit()
            u1_token = create_access_token(u1.email)
        finally:
            db.close()

        app.dependency_overrides[get_db] = override_db
        client = TestClient(app)

        anon = client.get("/api/usage/history")
        assert anon.status_code == 401

        res = client.get("/api/usage/history", headers={"Authorization": f"Bearer {u1_token}"})
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["success"] is True
        assert len(body["data"]) == 1
        assert body["data"][0]["logDate"] == "2026-12-21"
        assert body["data"][0]["timeOfDay"] == "AM"
    finally:
        if prev_override is not None:
            app.dependency_overrides[get_db] = prev_override
        else:
            app.dependency_overrides.pop(get_db, None)
        engine.dispose()
