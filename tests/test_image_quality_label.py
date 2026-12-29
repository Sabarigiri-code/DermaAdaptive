import math
from pathlib import Path
import pytest

from app.ai import (
    QUALITY_HIGH_THRESHOLD,
    QUALITY_MEDIUM_THRESHOLD,
    get_image_quality_label,
)
from app.adaptive_engine import (
    HIGH_RELIABILITY_THRESHOLD,
    MEDIUM_RELIABILITY_THRESHOLD,
)


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def test_quality_thresholds_match_existing_reliability_scale():
    """Image-quality thresholds reuse the project's existing 50/75 scale without shifting them."""
    assert QUALITY_MEDIUM_THRESHOLD == MEDIUM_RELIABILITY_THRESHOLD * 100.0
    assert QUALITY_HIGH_THRESHOLD == HIGH_RELIABILITY_THRESHOLD * 100.0


@pytest.mark.parametrize(
    "score,expected",
    [
        (-5.0, "LOW"),
        (0.0, "LOW"),
        (49.9, "LOW"),
        (50.0, "MEDIUM"),
        (62.5, "MEDIUM"),
        (74.9, "MEDIUM"),
        (75.0, "HIGH"),
        (88.5, "HIGH"),
        (100.0, "HIGH"),
        (math.nan, "LOW"),
        (math.inf, "LOW"),
        ("invalid", "LOW"),
    ],
)
def test_get_image_quality_label_boundaries(score, expected):
    assert get_image_quality_label(score) == expected


def test_dashboard_renders_matching_quality_label():
    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    assert 'id="res-quality-score"' in html
    assert 'id="res-quality-label"' in html
    assert "function getImageQualityMeta(" in html
    assert "numeric >= 75" in html
    assert "numeric >= 50" in html
    assert "getImageQualityMeta(res.image_quality_score, res.image_quality_label)" in html
    assert "getImageQualityMeta(pt.quality_score, pt.quality_label)" in html
