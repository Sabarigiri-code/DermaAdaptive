import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
STYLE_CSS = ROOT / "static" / "css" / "style.css"
DASHBOARD_HTML = ROOT / "static" / "dashboard.html"


def test_navbar_container_is_sticky_so_dashboard_navbar_stays_visible():
    """Verify #navbar-container carries position: sticky so inner .navbar stays pinned while scrolling."""
    css = STYLE_CSS.read_text(encoding="utf-8")
    html = DASHBOARD_HTML.read_text(encoding="utf-8")

    # Dashboard places #navbar-container directly inside <body>
    assert re.search(r"<body>\s*<div id=\"navbar-container\"></div>", html) is not None
    # No overflow: hidden on body that would break sticky positioning
    body_block = re.search(r"\bbody\s*\{(.*?)\}", css, re.DOTALL)
    assert body_block is not None
    assert "overflow: hidden" not in body_block.group(1)

    # #navbar-container must be sticky at top: 0 with z-index below modals (1200) and toasts (9999)
    container_block = re.search(r"#navbar-container\s*\{(.*?)\}", css, re.DOTALL)
    assert container_block is not None
    rules = container_block.group(1)
    assert "position: sticky;" in rules
    assert "top: 0;" in rules
    assert "z-index: 1000;" in rules

    # Keeps normal flow (not position: fixed) and zero backdrop-filter
    assert "position: fixed" not in rules
    assert "backdrop-filter" not in css
