import re
import shutil
import subprocess
from pathlib import Path

import pytest


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def test_dashboard_view_recommended_products_markup_and_wiring():
    content = DASHBOARD_HTML.read_text(encoding="utf-8")

    # Initially hidden, accessible, mobile-friendly link directly to existing recommendations page
    cta_match = re.search(
        r'<div\s+id="view-recommendations-cta"([^>]*)>([\s\S]*?)</div>',
        content,
    )
    assert cta_match is not None
    cta_attrs, cta_inner = cta_match.group(1), cta_match.group(2)
    assert 'aria-hidden="true"' in cta_attrs
    assert "display: none" in cta_attrs

    assert 'id="btn-view-recommendations"' in cta_inner
    assert 'href="/recommendations.html"' in cta_inner
    assert "View Recommended Products" in cta_inner
    assert "aria-label=" in cta_inner
    assert "width: 100%" in cta_inner
    assert "min-height: 44px" in cta_inner

    # Handler resets/hides CTA on photo change, analysis start, failure, and shows only on success
    assert "function setRecommendedProductsVisible(visible)" in content
    assert "setRecommendedProductsVisible(false)" in content
    assert "const isSuccess = Boolean(res && res.success);" in content
    assert "setRecommendedProductsVisible(isSuccess);" in content


def test_dashboard_view_recommended_products_state_transitions():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not available in environment")

    content = DASHBOARD_HTML.read_text(encoding="utf-8")
    start = content.index("function setRecommendedProductsVisible(visible)")
    end = content.index("\n    fetchEnvironmentContext();")
    snippet = content[start:end]

    script = f"""
const assert = require('assert');

function makeEl(initDisplay = '', initAttrs = {{}}) {{
  return {{
    style: {{ display: initDisplay }},
    attrs: {{ ...initAttrs }},
    innerText: '',
    innerHTML: '',
    src: '',
    disabled: false,
    listeners: {{}},
    setAttribute(k, v) {{ this.attrs[k] = String(v); }},
    getAttribute(k) {{ return this.attrs[k]; }},
    addEventListener(type, fn) {{ this.listeners[type] = fn; }},
  }};
}}

const elements = {{
  'view-recommendations-cta': makeEl('none', {{ 'aria-hidden': 'true' }}),
  'ai-results': makeEl('none'),
  'ai-empty-prompt': makeEl('flex'),
  'res-skin-type': makeEl(),
  'res-quality-score': makeEl(),
  'res-quality-label': makeEl(),
  'features-list': makeEl(),
  'concerns-tags': makeEl(),
  'image-preview': makeEl(),
  'preview-container': makeEl('none'),
  'upload-placeholder': makeEl('block'),
}};

const imageInput = makeEl();
const previewContainer = elements['preview-container'];
const imagePreview = elements['image-preview'];
const uploadPlaceholder = elements['upload-placeholder'];
const btnQuality = makeEl();
const btnAnalyze = makeEl();
let selectedFile = null;
let progressCalls = 0;

const document = {{
  getElementById(id) {{ return elements[id] || null; }},
}};
const alerts = [];
function showAlert(id, msg, type) {{ alerts.push({{ id, msg, type }}); }}
function loadProgress() {{ progressCalls += 1; }}
function getImageQualityMeta(score, explicitLabel) {{
  const label = explicitLabel || (Number(score) >= 75 ? 'HIGH' : (Number(score) >= 50 ? 'MEDIUM' : 'LOW'));
  return {{ label, cls: label === 'HIGH' ? 'badge-green' : (label === 'MEDIUM' ? 'badge-orange' : 'badge-red') }};
}}
function FormData() {{ this.append = () => {{}}; }}
function FileReader() {{
  this.onload = null;
  this.readAsDataURL = () => {{ if (this.onload) this.onload({{ target: {{ result: 'data:image/png;base64,abc' }} }}); }};
}}

let uploadBehavior = null;
const api = {{
  async upload(url) {{
    return uploadBehavior(url);
  }},
}};

{snippet}

(async () => {{
  const cta = elements['view-recommendations-cta'];

  // 1. Initially hidden
  assert.strictEqual(cta.style.display, 'none');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'true');

  // 2. Select image -> stays hidden
  imageInput.listeners.change({{ target: {{ files: [{{ name: 'face.png' }}] }} }});
  assert.strictEqual(cta.style.display, 'none');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'true');

  // 3. Successful analysis -> button becomes visible & loadProgress runs once
  let resolveSlow = null;
  uploadBehavior = () => Promise.resolve({{
    success: true,
    skin_type: 'oily',
    image_quality_score: 88.5,
    features: [{{ feature_name: 'texture', value: 0.4 }}],
    detected_concerns: ['enlarged_pores'],
    message: 'Skin analysis completed successfully.',
  }});
  await btnAnalyze.listeners.click();
  assert.strictEqual(cta.style.display, 'flex');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'false');
  assert.strictEqual(progressCalls, 1);

  // 4. Starting a new analysis hides button immediately while pending
  uploadBehavior = () => new Promise((res) => {{ resolveSlow = res; }});
  const pending = btnAnalyze.listeners.click();
  assert.strictEqual(cta.style.display, 'none');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'true');
  resolveSlow({{
    success: false,
    skin_type: 'unknown',
    image_quality_score: 20.0,
    features: [],
    detected_concerns: [],
    message: 'No clear face detected.',
  }});
  await pending;

  // 5. Failed analysis (success: false) keeps button hidden & does not refresh progress
  assert.strictEqual(cta.style.display, 'none');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'true');
  assert.strictEqual(progressCalls, 1);

  // 6. Successful analysis shows button again, then thrown error hides it
  uploadBehavior = () => Promise.resolve({{
    success: true,
    skin_type: 'normal',
    image_quality_score: 90.0,
    features: [],
    detected_concerns: [],
    message: 'OK',
  }});
  await btnAnalyze.listeners.click();
  assert.strictEqual(cta.style.display, 'flex');
  assert.strictEqual(progressCalls, 2);

  uploadBehavior = () => Promise.reject(new Error('Network error'));
  await btnAnalyze.listeners.click();
  assert.strictEqual(cta.style.display, 'none');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'true');

  // 7. Successful analysis followed by selecting a new photo resets/hides button and results
  uploadBehavior = () => Promise.resolve({{
    success: true,
    skin_type: 'dry',
    image_quality_score: 85.0,
    features: [],
    detected_concerns: [],
    message: 'OK',
  }});
  await btnAnalyze.listeners.click();
  assert.strictEqual(cta.style.display, 'flex');
  imageInput.listeners.change({{ target: {{ files: [{{ name: 'face2.png' }}] }} }});
  assert.strictEqual(cta.style.display, 'none');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'true');
  assert.strictEqual(elements['ai-results'].style.display, 'none');
  assert.strictEqual(elements['ai-empty-prompt'].style.display, 'flex');

  // 8. Quality check failure hides button
  setRecommendedProductsVisible(true);
  uploadBehavior = () => Promise.resolve({{ is_valid: false, message: 'Too blurry' }});
  await btnQuality.listeners.click();
  assert.strictEqual(cta.style.display, 'none');
  assert.strictEqual(cta.getAttribute('aria-hidden'), 'true');

  console.log('ALL_DASHBOARD_CTA_STATES_OK');
}})().catch((err) => {{
  console.error(err);
  process.exit(1);
}});
"""
    proc = subprocess.run([node, "-e", script], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "ALL_DASHBOARD_CTA_STATES_OK" in proc.stdout
