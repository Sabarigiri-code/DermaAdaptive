import json
import re
import subprocess
from pathlib import Path


PRODUCTS_HTML = Path(__file__).resolve().parent.parent / "static" / "products.html"


def _read_products_html() -> str:
    return PRODUCTS_HTML.read_text(encoding="utf-8")


def test_product_modal_layout_dark_scrollbar_and_accessibility_rules():
    """Verify static CSS/ARIA rules keep header/close visible, style the dark scrollbar, and avoid backdrop-filter."""
    html = _read_products_html()

    # Dialog semantics and accessibility attributes
    assert 'id="productModal" class="product-modal-overlay"' in html
    assert 'role="dialog"' in html
    assert 'aria-modal="true"' in html
    assert 'aria-labelledby="modalTitle"' in html
    assert 'aria-hidden="true"' in html
    assert 'id="modalCloseBtn"' in html
    assert 'aria-label="Close product details"' in html
    assert 'class="product-modal-body" id="modalBody" tabindex="0"' in html

    # No backdrop-filter (scroll performance rule)
    assert "backdrop-filter" not in html

    # Flex-column modal shell sized for short viewports with fixed header/footer and scrolling body
    style_match = re.search(r"<style>(.*?)</style>", html, re.DOTALL)
    assert style_match is not None
    css = style_match.group(1)

    assert "max-height: min(90vh, 760px);" in css
    assert "max-height: min(90dvh, 760px);" in css
    assert "display: flex;\n      flex-direction: column;" in css
    assert "overflow: hidden;" in css
    assert "overscroll-behavior: contain;" in css
    assert "min-height: 0;\n      overflow-y: auto;" in css

    header_block = re.search(r"\.product-modal-header\s*\{(.*?)\}", css, re.DOTALL)
    footer_block = re.search(r"\.product-modal-footer\s*\{(.*?)\}", css, re.DOTALL)
    assert header_block is not None and "flex-shrink: 0;" in header_block.group(1)
    assert footer_block is not None and "flex-shrink: 0;" in footer_block.group(1)

    # Dark-themed scrollbar rules (Firefox + WebKit)
    assert "scrollbar-width: thin;" in css
    assert "scrollbar-color:" in css
    assert ".product-modal-body::-webkit-scrollbar" in css
    assert ".product-modal-body::-webkit-scrollbar-track" in css
    assert ".product-modal-body::-webkit-scrollbar-thumb" in css
    assert ".product-modal-body::-webkit-scrollbar-thumb:hover" in css

    # Mobile and short-viewport responsiveness
    assert "@media (max-width: 560px)" in css
    assert "@media (max-height: 620px)" in css
    assert "grid-template-columns: 1fr;" in css

    # Preserve catalogue-match view and navigation links
    assert 'id="matchedProductBanner"' in html
    assert 'href="/recommendations.html"' in html
    assert 'clearMatchedProductFilter()' in html


def test_product_modal_keyboard_close_scroll_lock_and_focus_restore():
    """Verify inline modal script closes on Escape, toggles aria-hidden, unlocks body scroll, and restores focus."""
    html = _read_products_html()
    script_match = re.search(r"<script>\s*(let allProducts = \[\];.*?)</script>", html, re.DOTALL)
    assert script_match is not None
    script_src = script_match.group(1)

    node_code = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

const scriptSrc = %s;
new vm.Script(scriptSrc);

const listeners = {};
const body = { style: { overflow: 'auto' } };
const trigger = {
  focused: false,
  isConnected: true,
  focus() { this.focused = true; }
};
const closeBtn = {
  focused: false,
  focus() { this.focused = true; }
};
const modalBody = { scrollTop: 120 };
const modal = {
  style: { display: 'none' },
  attrs: { 'aria-hidden': 'true' },
  setAttribute(k, v) { this.attrs[k] = v; },
  getAttribute(k) { return this.attrs[k]; },
  querySelectorAll() { return [closeBtn, trigger]; }
};
const elements = {
  productModal: modal,
  modalBody,
  modalCloseBtn: closeBtn,
  modalTitle: { innerText: '' },
  modalBrand: { innerText: '' },
  modalCategory: { innerText: '' },
  modalDesc: { innerText: '' },
  modalSuitability: { innerText: '' },
  modalPrice: { innerText: '' },
  modalIngredients: { innerHTML: '', appendChild() {} },
};

const ctx = {
  document: {
    body,
    activeElement: trigger,
    getElementById(id) { return elements[id] || null; },
    createElement() { return { style: {}, className: '', textContent: '', appendChild() {} }; },
    addEventListener(type, fn) { listeners[type] = fn; },
    querySelectorAll() { return []; },
  },
  window: { location: { search: '', pathname: '/products.html' }, history: { replaceState() {} } },
  api: {
    async get() {
      return {
        data: {
          product: { id: 1, name: 'Test Lotion', brand: 'Test', categoryName: 'Moisturizer', description: 'Desc', skinTypeSuitability: 'all', price: 650 },
          ingredients: []
        }
      };
    }
  },
  showToast() {},
  escapeHtml(s) { return String(s); },
  URLSearchParams, Map,
  console,
};
ctx.window.document = ctx.document;
vm.createContext(ctx);
vm.runInContext(scriptSrc, ctx);

(async () => {
  await ctx.inspectProduct(1);
  assert.equal(modal.style.display, 'flex');
  assert.equal(modal.getAttribute('aria-hidden'), 'false');
  assert.equal(body.style.overflow, 'hidden');
  assert.equal(modalBody.scrollTop, 0);
  assert.equal(closeBtn.focused, true);

  let prevented = false;
  listeners.keydown({ key: 'Escape', preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.equal(modal.style.display, 'none');
  assert.equal(modal.getAttribute('aria-hidden'), 'true');
  assert.equal(body.style.overflow, 'auto');
  assert.equal(trigger.focused, true);
  console.log('OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
""" % json.dumps(script_src)

    result = subprocess.run(["node"], input=node_code, capture_output=True, text=True, encoding="utf-8", check=False)
    assert result.returncode == 0, f"Node check failed:\nSTDOUT:{result.stdout}\nSTDERR:{result.stderr}"
    assert result.stdout.strip() == "OK"
