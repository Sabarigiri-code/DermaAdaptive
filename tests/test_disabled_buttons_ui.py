import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
RECS_HTML = ROOT / "static" / "recommendations.html"
DASHBOARD_HTML = ROOT / "static" / "dashboard.html"


def _extract_style(html: str) -> str:
    match = re.search(r"<style>(.*?)</style>", html, re.DOTALL)
    assert match is not None, "Expected <style> block"
    return match.group(1)


def test_recommendations_action_buttons_disabled_and_focus_styles():
    """Verify Run Adaptive Algorithm and Standard Recompute have accessible disabled and focus-visible rules."""
    html = RECS_HTML.read_text(encoding="utf-8")
    css = _extract_style(html)

    assert 'id="runAdaptiveBtn"' in html
    assert 'id="generateRecBtn"' in html
    assert "runAdaptiveBtn.disabled = !hasPhotoAnalysis;" in html
    assert "generateRecBtn.disabled = !hasPhotoAnalysis;" in html
    assert "backdrop-filter" not in html

    # Shared disabled/hover reset
    assert "#runAdaptiveBtn:disabled" in css
    assert "#runAdaptiveBtn:disabled:hover" in css
    assert "#generateRecBtn:disabled" in css
    assert "#generateRecBtn:disabled:hover" in css
    assert "cursor: not-allowed;" in css
    assert "box-shadow: none;" in css
    assert "transform: none;" in css
    assert "opacity:" in css

    # Per-button muted disabled palette (removes emerald glow from Run Adaptive)
    assert "background: #1F2937;" in css
    assert "color: #9CA3AF;" in css

    # Enabled keyboard focus indicator preserved
    assert "#runAdaptiveBtn:not(:disabled):focus-visible" in css
    assert "#generateRecBtn:not(:disabled):focus-visible" in css
    assert "outline: 2px solid var(--primary, #10B981);" in css


def test_dashboard_analyze_button_disabled_and_focus_styles():
    """Verify #btn-analyze has accessible disabled and focus-visible rules without altering its JS gating."""
    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    css = _extract_style(html)

    assert 'id="btn-analyze" class="btn btn-primary btn-sm" disabled' in html
    assert "btnAnalyze.disabled = false;" in html
    assert "btnAnalyze.disabled = true;" in html
    assert "backdrop-filter" not in html

    block = re.search(
        r"#btn-analyze:disabled,\s*#btn-analyze:disabled:hover\s*\{(.*?)\}",
        css,
        re.DOTALL,
    )
    assert block is not None
    rules = block.group(1)
    assert "background: #1F2937;" in rules
    assert "color: #9CA3AF;" in rules
    assert "box-shadow: none;" in rules
    assert "transform: none;" in rules
    assert "cursor: not-allowed;" in rules
    assert "opacity:" in rules

    focus_block = re.search(
        r"#btn-analyze:not\(:disabled\):focus-visible\s*\{(.*?)\}",
        css,
        re.DOTALL,
    )
    assert focus_block is not None
    assert "outline: 2px solid var(--primary, #10B981);" in focus_block.group(1)
