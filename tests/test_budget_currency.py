from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.adaptive_engine import score_product_adaptively
from app.db import Base, get_db
from app.main import app
from app.models import Product, ProductCategory
from app.recommendation import (
    BUDGET_LOW_MAX_INR,
    BUDGET_MEDIUM_MAX_INR,
    SCORE_BUDGET_MATCH,
    matches_budget,
)


def test_matches_budget_tier_boundaries():
    assert BUDGET_LOW_MAX_INR == 600.0
    assert BUDGET_MEDIUM_MAX_INR == 1200.0

    # LOW boundary: <= ₹600
    assert matches_budget("LOW", 0.0) is True
    assert matches_budget("LOW", 599.99) is True
    assert matches_budget("LOW", 600.0) is True
    assert matches_budget("LOW", 600.01) is False
    assert matches_budget("LOW", 1200.0) is False
    assert matches_budget("LOW", 1500.0) is False

    # MEDIUM boundary: <= ₹1,200
    assert matches_budget("MEDIUM", 0.0) is True
    assert matches_budget("MEDIUM", 600.0) is True
    assert matches_budget("MEDIUM", 600.01) is True
    assert matches_budget("MEDIUM", 1199.99) is True
    assert matches_budget("MEDIUM", 1200.0) is True
    assert matches_budget("MEDIUM", 1200.01) is False
    assert matches_budget("MEDIUM", 1500.0) is False

    # HIGH: all prices allowed
    assert matches_budget("HIGH", 0.0) is True
    assert matches_budget("HIGH", 600.0) is True
    assert matches_budget("HIGH", 1200.0) is True
    assert matches_budget("HIGH", 1200.01) is True
    assert matches_budget("HIGH", 2500.0) is True

    # Case/whitespace normalization & unknown tier
    assert matches_budget(" low ", 600.0) is True
    assert matches_budget("Medium", 1200.0) is True
    assert matches_budget("UNKNOWN", 500.0) is False


def test_standard_and_adaptive_apply_identical_inr_budget_rule(tmp_path):
    """Standard generate and adaptive base scoring must apply identical INR budget bonuses at boundaries."""
    db_path = tmp_path / "budget_rules.db"
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    Base.metadata.create_all(bind=eng)
    previous_override = app.dependency_overrides.get(get_db)

    def override_budget_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    try:
        db = Session()
        cat = ProductCategory(name="Cleanser", step_order=1, description="Cleansers")
        db.add(cat)
        db.flush()

        boundary_prices = [
            ("Price 600.00", Decimal("600.00")),
            ("Price 600.01", Decimal("600.01")),
            ("Price 1200.00", Decimal("1200.00")),
            ("Price 1200.01", Decimal("1200.01")),
        ]
        prods = []
        for name, price in boundary_prices:
            p = Product(
                category_id=cat.id,
                name=name,
                brand="BudgetTest",
                skin_type_suitability="all",
                price=price,
                description="Neutral cleanser",
                is_active=True,
            )
            db.add(p)
            prods.append(p)
        db.commit()
        for p in prods:
            db.refresh(p)
        db.close()

        app.dependency_overrides[get_db] = override_budget_db
        client = TestClient(app)

        expected = {
            "LOW": {"Price 600.00": True, "Price 600.01": False, "Price 1200.00": False, "Price 1200.01": False},
            "MEDIUM": {"Price 600.00": True, "Price 600.01": True, "Price 1200.00": True, "Price 1200.01": False},
            "HIGH": {"Price 600.00": True, "Price 600.01": True, "Price 1200.00": True, "Price 1200.01": True},
        }

        # Standard baseline for neutral "all" skin + 0 concerns + 0 comedo (+10):
        # without budget = 30.0 (20 + 10); with budget = 40.0 (+ SCORE_BUDGET_MATCH).
        # Adaptive baseline also includes low irritancy (+10):
        # without budget = 40.0 (20 + 10 + 10); with budget = 50.0 (+ SCORE_BUDGET_MATCH).
        for tier, exp_map in expected.items():
            reg = client.post("/api/auth/register", json={
                "email": f"budget_{tier.lower()}@test.com",
                "password": "Password123!",
                "full_name": f"Budget {tier}",
            })
            assert reg.status_code in (200, 201), reg.text
            token = reg.json().get("access_token") or reg.json().get("token")
            headers = {"Authorization": f"Bearer {token}"}

            prof = client.put("/api/profile", headers=headers, json={"budgetLevel": tier})
            assert prof.status_code == 200, prof.text
            assert prof.json()["data"]["budgetLevel"] == tier

            # Run adaptive BEFORE generate so no prior recommendation triggers RETAIN_PREVIOUS
            adapt = client.post("/api/recommendations/adaptive", headers=headers)
            assert adapt.status_code == 200, adapt.text
            adapt_items = {
                item["product"]["name"]: Decimal(str(item["baseScore"]))
                for item in adapt.json()["data"]["finalRecommendation"]["allRankedProducts"]
            }

            gen = client.post("/api/recommendations/generate", headers=headers, json={})
            assert gen.status_code == 200, gen.text
            std_items = {
                item["product"]["name"]: (Decimal(str(item["matchScore"])), item["supportingFactors"] or "")
                for item in gen.json()["data"]["allRankedProducts"]
            }

            for prod_name, should_match in exp_map.items():
                std_score, std_factors = std_items[prod_name]
                adapt_base = adapt_items[prod_name]
                bonus = Decimal(str(SCORE_BUDGET_MATCH)) if should_match else Decimal("0")

                assert std_score == Decimal("30") + bonus, f"{tier}/{prod_name} std={std_score}"
                assert adapt_base == Decimal("40") + bonus, f"{tier}/{prod_name} adapt={adapt_base}"
                if should_match:
                    assert "budget" in std_factors.lower()
                else:
                    assert "budget" not in std_factors.lower()

        # Direct unit check confirming score_product_adaptively uses the exact same helper
        db = Session()
        try:
            live_prods = db.query(Product).all()
            for tier, exp_map in expected.items():
                for p in live_prods:
                    _, b_score, _, _, _, _ = score_product_adaptively(
                        p, "normal", [], tier, set(), "STABLE", {}, None, set(), set(), 0.0
                    )
                    expected_base = Decimal("40") + (Decimal(str(SCORE_BUDGET_MATCH)) if exp_map[p.name] else Decimal("0"))
                    assert b_score == expected_base
        finally:
            db.close()
    finally:
        if previous_override is not None:
            app.dependency_overrides[get_db] = previous_override
        else:
            app.dependency_overrides.pop(get_db, None)
        eng.dispose()


def test_profile_ui_shows_inr_budget_labels_and_preserves_codes():
    html_path = Path(__file__).resolve().parent.parent / "static" / "profile.html"
    content = html_path.read_text(encoding="utf-8")

    assert 'value="LOW"' in content
    assert 'value="MEDIUM"' in content
    assert 'value="HIGH"' in content
    assert "₹600" in content
    assert "₹1,200" in content
    assert "$20" not in content
    assert "$12" not in content
    assert "$45" not in content
    assert "$35" not in content


def test_profile_card_budget_syncs_immediately_and_refreshes_on_open():
    """Verify profile box refreshes on open (no stale freeze) and updates immediately after saving budget/skin profile."""
    import shutil
    import subprocess

    root = Path(__file__).resolve().parent.parent
    profile_html = (root / "static" / "profile.html").read_text(encoding="utf-8")
    app_js = (root / "static" / "js" / "app.js").read_text(encoding="utf-8")

    # profile.html notifies the navbar profile card immediately on successful save
    assert "window.updateProfileCardSnapshot({ budgetLevel: payload.budgetLevel })" in profile_html
    assert "window.updateProfileCardSnapshot({ skinType: payload.selfReportedSkinType })" in profile_html

    # app.js no longer freezes snapshotLoaded = true after first open
    assert "snapshotLoaded" not in app_js

    node = shutil.which("node")
    if node:
        start = app_js.index("function formatProfileBudgetLabel(budget)")
        end = app_js.index("function initProfileMenu()")
        snippet = app_js[start:end]
        node_code = f"""
const assert = require('node:assert/strict');
const elements = {{
  'profile-stat-skin': {{ textContent: 'Oily' }},
  'profile-stat-budget': {{ textContent: '≤ ₹1.2K' }},
  'profile-stat-scans': {{ textContent: '1' }},
}};
const document = {{ getElementById(id) {{ return elements[id] || null; }} }};
const window = {{}};
const api = {{ async get() {{ return {{ data: {{}} }}; }} }};
{snippet}

assert.equal(formatProfileBudgetLabel('LOW'), '≤ ₹600');
assert.equal(formatProfileBudgetLabel('MEDIUM'), '≤ ₹1.2K');
assert.equal(formatProfileBudgetLabel('HIGH'), 'Flex');
assert.equal(formatProfileBudgetLabel(''), 'Unset');

window.updateProfileCardSnapshot({{ budgetLevel: 'LOW' }});
assert.equal(elements['profile-stat-budget'].textContent, '≤ ₹600');
window.updateProfileCardSnapshot({{ budgetLevel: 'HIGH', skinType: 'combination' }});
assert.equal(elements['profile-stat-budget'].textContent, 'Flex');
assert.equal(elements['profile-stat-skin'].textContent, 'Combination');
console.log('PROFILE_CARD_SYNC_OK');
"""
        proc = subprocess.run([node], input=node_code, capture_output=True, text=True, encoding="utf-8", check=False)
        assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
        assert "PROFILE_CARD_SYNC_OK" in proc.stdout
