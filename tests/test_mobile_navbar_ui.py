import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
STYLE_CSS = ROOT / "static" / "css" / "style.css"
APP_JS = ROOT / "static" / "js" / "app.js"


def test_mobile_navbar_is_compact_accessible_and_preserves_sticky():
    """Verify @media (max-width: 768px) compacts the navbar while keeping all links and sticky behavior."""
    css = STYLE_CSS.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")

    # Sticky behavior and no backdrop-filter preserved
    container_block = re.search(r"#navbar-container\s*\{(.*?)\}", css, re.DOTALL)
    assert container_block is not None
    assert "position: sticky;" in container_block.group(1)
    assert "top: 0;" in container_block.group(1)
    assert "z-index: 1000;" in container_block.group(1)
    assert "backdrop-filter" not in css

    # Desktop navbar remains unchanged
    desktop_navbar = re.search(r"\.navbar\s*\{(.*?)\}", css, re.DOTALL)
    assert desktop_navbar is not None
    assert "padding: 0.9rem 2rem;" in desktop_navbar.group(1)

    # Scoped mobile breakpoint rules
    mobile_match = re.search(r"@media\s*\(max-width:\s*768px\)\s*\{(.*?)\n\}", css, re.DOTALL)
    assert mobile_match is not None
    mobile_css = mobile_match.group(1)

    assert "padding: 0.45rem 0.75rem;" in mobile_css
    assert "gap: 0.4rem;" in mobile_css
    assert "font-size: 1.08rem;" in mobile_css
    assert "width: 28px;" in mobile_css
    assert "height: 28px;" in mobile_css
    assert "flex-wrap: wrap;" in mobile_css
    assert "overflow-x: auto" not in mobile_css  # keeps #profile-dropdown unclipped
    assert "font-size: 0.74rem;" in mobile_css
    assert "padding: 0.28rem 0.5rem;" in mobile_css
    assert "display: none" not in mobile_css  # no nav links hidden on mobile
    assert "right: 0;" in mobile_css
    assert "right: 50%" not in mobile_css  # prevents mobile dropdown right-edge clipping
    assert "max-width: calc(100vw - 1.5rem);" in mobile_css

    # Every authenticated and guest navigation link remains rendered in app.js
    for href in (
        "/dashboard.html",
        "/recommendations.html",
        "/products.html",
        "/restrictions.html",
        "/profile.html",
        "/index.html",
        "/login.html",
        "/register.html",
    ):
        assert f'href="{href}"' in js
