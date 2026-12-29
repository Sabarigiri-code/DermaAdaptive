import re
import xml.etree.ElementTree as ET
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def test_favicon_svg_is_valid_and_local():
    favicon = STATIC_DIR / "favicon.svg"
    assert favicon.is_file(), "static/favicon.svg is missing"

    svg_text = favicon.read_text(encoding="utf-8")
    root = ET.fromstring(svg_text)
    assert root.tag.endswith("svg")
    assert root.attrib.get("viewBox") == "0 0 64 64"

    # Must stay completely local with no remote images/fonts
    assert "http://" not in svg_text.replace("http://www.w3.org/2000/svg", "")
    assert "https://" not in svg_text
    assert "<text" not in svg_text.lower()
    assert "<image" not in svg_text.lower()


def test_all_html_pages_link_to_existing_favicon_and_endpoint_serves_it():
    html_files = sorted(STATIC_DIR.glob("*.html"))
    assert len(html_files) >= 8

    for html_file in html_files:
        content = html_file.read_text(encoding="utf-8")
        match = re.search(
            r'<link\s+rel="icon"\s+type="image/svg\+xml"\s+href="([^"]+)"\s*/?>',
            content,
        )
        assert match is not None, f"{html_file.name} is missing the SVG favicon link"
        href = match.group(1)
        assert href == "/favicon.svg", f"{html_file.name} has unexpected favicon href: {href}"
        target = STATIC_DIR / href.lstrip("/")
        assert target.is_file(), f"{html_file.name} links to missing file {target}"

    client = TestClient(app)
    res = client.get("/favicon.svg")
    assert res.status_code == 200
    assert "svg" in res.headers.get("content-type", "").lower()
    assert "<svg" in res.text
