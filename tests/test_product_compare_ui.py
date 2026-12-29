import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


PRODUCTS_HTML = Path(__file__).resolve().parent.parent / "static" / "products.html"


def test_product_compare_markup_fields_and_existing_features_intact():
    """Verify comparison tray/panel markup, required disclaimer, and intact existing catalog features."""
    html = PRODUCTS_HTML.read_text(encoding="utf-8")

    # Comparison UI elements
    assert 'id="compareTray"' in html
    assert 'id="compareCountBadge"' in html
    assert 'id="btnOpenCompare"' in html
    assert 'id="comparePanel"' in html
    assert 'id="compareTableContainer"' in html
    assert "Not provided" in html
    assert "no ingredient effects are inferred" in html
    assert "no clinical superiority claim is made" in html
    assert "backdrop-filter" not in html

    # Required catalogue fields only
    assert "Price (INR)" in html
    assert "Category" in html
    assert "Skin-Type Suitability" in html
    assert "Ingredients" in html
    assert "Comedogenic Rating" in html
    assert "Irritancy Rating" in html

    # Existing Safe Alternative Finder, product modal, and catalogue filtering remain intact
    assert 'id="altFinderSection"' in html
    assert 'id="productModal"' in html
    assert 'id="categoryFilters"' in html
    assert "filterProducts()" in html
    assert "selectCategory(" in html
    assert "clearMatchedProductFilter()" in html


def test_product_compare_selection_limit_fields_and_missing_values():
    """Verify selecting/removing, 3-product limit, field formatting, zero ratings, and 'Not provided' fallbacks."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not available in environment")

    html = PRODUCTS_HTML.read_text(encoding="utf-8")
    script_match = re.search(r"<script>\s*(let allProducts = \[\];.*?)</script>", html, re.DOTALL)
    assert script_match is not None
    script_src = script_match.group(1)

    node_code = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

function makeEl() {
  return {
    innerHTML: '',
    textContent: '',
    className: '',
    disabled: false,
    style: { display: '' },
    attrs: {},
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return this.attrs[k]; },
    scrollIntoView() {},
  };
}

const elements = {
  compareTray: makeEl(),
  compareChips: makeEl(),
  compareCountBadge: makeEl(),
  btnOpenCompare: makeEl(),
  compareStatusMsg: makeEl(),
  comparePanel: makeEl(),
  compareTableContainer: makeEl(),
};
const toasts = [];
const ctx = {
  document: {
    getElementById(id) { return elements[id] || null; },
    querySelectorAll() { return []; },
    addEventListener() {},
  },
  window: { location: { search: '', pathname: '/products.html' }, history: { replaceState() {} } },
  api: {
    async get(url) {
      if (url.endsWith('/1')) {
        return {
          data: {
            product: { id: 1, name: 'Product One', brand: 'BrandA', categoryName: 'Cleanser', skinTypeSuitability: 'oily', price: 450 },
            ingredients: [
              { inciName: 'Glycerin', comedogenicRating: 0, irritancyRating: 0 },
              { inciName: 'Niacinamide', comedogenicRating: 0, irritancyRating: 1 },
            ],
          },
        };
      }
      if (url.endsWith('/2')) {
        return {
          data: {
            product: { id: 2, name: 'Product Two', brand: null, categoryName: '', skinTypeSuitability: null, price: null },
            ingredients: [],
          },
        };
      }
      if (url.endsWith('/3')) {
        return {
          data: {
            product: { id: 3, name: 'Product Three', brand: 'BrandC', categoryName: 'Serum', skinTypeSuitability: 'all', price: 799 },
            ingredients: [
              { inciName: 'Mystery Active', comedogenicRating: null, irritancyRating: undefined },
            ],
          },
        };
      }
      throw new Error('Unexpected URL: ' + url);
    },
  },
  showToast(msg) { toasts.push(msg); },
  escapeHtml(v) {
    return String(v ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  },
  URLSearchParams, Map, Array, Number, String, console,
};
ctx.window.document = ctx.document;
vm.createContext(ctx);
vm.runInContext(%s, ctx);

(async () => {
  ctx.allProducts = [
    { id: 1, name: 'Product One' },
    { id: 2, name: 'Product Two' },
    { id: 3, name: 'Product Three' },
    { id: 4, name: 'Product Four' },
  ];

  // 1. Add up to 3 products cleanly
  assert.equal(ctx.toggleCompareProduct(1).action, 'added');
  assert.equal(elements.compareTray.style.display, 'block');
  assert.equal(elements.btnOpenCompare.disabled, true); // < 2 selected

  assert.equal(ctx.toggleCompareProduct(2).action, 'added');
  assert.equal(elements.btnOpenCompare.disabled, false); // >= 2 selected
  assert.equal(ctx.toggleCompareProduct(3).action, 'added');
  assert.equal(elements.compareCountBadge.textContent, '3 / 3 Selected');

  // 2. 4th product blocked without replacing existing selection
  const fourth = ctx.toggleCompareProduct(4);
  assert.equal(fourth.ok, false);
  assert.equal(fourth.action, 'limit_reached');
  assert.equal(elements.compareCountBadge.textContent, '3 / 3 Selected');
  assert.match(elements.compareStatusMsg.textContent, /up to 3 products/i);
  assert.equal(toasts.length, 1);

  // 3. Open comparison view -> verify values, numeric 0 preserved, missing values -> "Not provided"
  await ctx.openComparisonView();
  assert.equal(elements.comparePanel.style.display, 'block');
  const html = elements.compareTableContainer.innerHTML;
  assert.match(html, /Product One/);
  assert.match(html, /₹450/);
  assert.match(html, /Glycerin: 0/);
  assert.match(html, /Niacinamide: 1/);
  assert.match(html, /Mystery Active: Not provided/);
  assert.match(html, /Not provided/);
  assert.doesNotMatch(html, /winner|better|worse|clinically superior/i);

  // 4. Remove one product -> updates count and keeps comparison view open (2 left)
  ctx.removeCompareProduct(2);
  assert.equal(elements.compareCountBadge.textContent, '2 / 3 Selected');
  assert.equal(elements.comparePanel.style.display, 'block');

  // 5. Remove another -> < 2 left hides comparison panel
  ctx.toggleCompareProduct(1);
  assert.equal(elements.compareCountBadge.textContent, '1 / 3 Selected');
  assert.equal(elements.comparePanel.style.display, 'none');
  assert.equal(elements.btnOpenCompare.disabled, true);

  // 6. Clear all hides tray
  ctx.clearCompareProducts();
  assert.equal(elements.compareTray.style.display, 'none');
  assert.equal(elements.compareCountBadge.textContent, '0 / 3 Selected');

  // 7. Helper formatting edge cases
  assert.equal(ctx.formatCompareRating(0), '0');
  assert.equal(ctx.formatCompareRating(null), 'Not provided');
  assert.equal(ctx.formatComparePrice(0), '₹0');
  assert.equal(ctx.formatComparePrice(null), 'Not provided');
  assert.equal(ctx.formatCompareValue('   '), 'Not provided');

  console.log('PRODUCT_COMPARE_OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
""" % json.dumps(script_src)

    proc = subprocess.run(["node"], input=node_code, capture_output=True, text=True, encoding="utf-8", check=False)
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "PRODUCT_COMPARE_OK" in proc.stdout
