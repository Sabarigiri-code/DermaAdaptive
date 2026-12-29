import re
from pathlib import Path


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def test_dashboard_date_picker_icon_dark_theme_visibility():
    """Verify #usage-date uses scoped dark color-scheme and visible native picker indicator."""
    html = DASHBOARD_HTML.read_text(encoding="utf-8")

    # Preserve native date input and existing local-date default behavior
    assert '<input type="date" id="usage-date" class="form-input" required>' in html
    assert "document.getElementById('usage-date').value = formatLocalDateKey(new Date());" in html
    assert "backdrop-filter" not in html

    style_match = re.search(r"<style>(.*?)</style>", html, re.DOTALL)
    assert style_match is not None
    css = style_match.group(1)

    date_input_block = re.search(r"#usage-date\s*\{(.*?)\}", css, re.DOTALL)
    assert date_input_block is not None
    assert "color-scheme: dark;" in date_input_block.group(1)

    indicator_block = re.search(
        r"#usage-date::-webkit-calendar-picker-indicator\s*\{(.*?)\}",
        css,
        re.DOTALL,
    )
    assert indicator_block is not None
    indicator_css = indicator_block.group(1)
    assert "opacity: 0.9;" in indicator_css
    assert "cursor: pointer;" in indicator_css
    assert "invert(" not in indicator_css

    indicator_hover_block = re.search(
        r"#usage-date::-webkit-calendar-picker-indicator:hover\s*\{(.*?)\}",
        css,
        re.DOTALL,
    )
    assert indicator_hover_block is not None
    assert "opacity: 1;" in indicator_hover_block.group(1)
