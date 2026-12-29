import re
from pathlib import Path


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def test_usage_form_mobile_grid_prevents_horizontal_overflow():
    """Verify Log Product Usage card uses scoped responsive grid rules to prevent 390px overflow."""
    html = DASHBOARD_HTML.read_text(encoding="utf-8")

    # Card and nested Routine Slot / Application Date row carry scoped classes
    assert 'class="glass-card usage-log-card"' in html
    assert 'class="grid-2 usage-meta-grid"' in html
    assert 'id="usage-time-of-day"' in html
    assert 'id="usage-date"' in html
    assert "backdrop-filter" not in html

    style_match = re.search(r"<style>(.*?)</style>", html, re.DOTALL)
    assert style_match is not None
    css = style_match.group(1)

    # Single shrinkable column preserves the existing stacked desktop layout (seen in live baseline)
    # and eliminates the nested minmax(320px, 1fr) overflow on 390x844 mobile viewports
    grid_block = re.search(r"\.usage-meta-grid\s*\{(.*?)\}", css, re.DOTALL)
    assert grid_block is not None
    assert "grid-template-columns: minmax(0, 1fr);" in grid_block.group(1)
    assert "gap: 0;" in grid_block.group(1)

    # Card & controls constrain width to container
    card_block = re.search(r"\.usage-log-card\s*\{(.*?)\}", css, re.DOTALL)
    assert card_block is not None and "min-width: 0;" in card_block.group(1)

    controls_block = re.search(
        r"\.usage-log-card\s+\.form-select,\s*\.usage-log-card\s+\.form-input\s*\{(.*?)\}",
        css,
        re.DOTALL,
    )
    assert controls_block is not None
    assert "width: 100%;" in controls_block.group(1)
    assert "min-width: 0;" in controls_block.group(1)
    assert "max-width: 100%;" in controls_block.group(1)
    assert "box-sizing: border-box;" in controls_block.group(1)

    group_block = re.search(r"\.usage-meta-grid\s+\.form-group\s*\{(.*?)\}", css, re.DOTALL)
    assert group_block is not None and "min-width: 0;" in group_block.group(1)
