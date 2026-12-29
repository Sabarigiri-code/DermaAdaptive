import shutil
import subprocess
from pathlib import Path

import pytest


RECOMMENDATIONS_HTML = Path(__file__).resolve().parent.parent / "static" / "recommendations.html"


def test_routine_card_markup_wiring_and_mobile_layout():
    content = RECOMMENDATIONS_HTML.read_text(encoding="utf-8")

    assert "function resolveSlotSelectionReason(prod, routineSlot)" in content
    assert "function getProductUsageInstructions(prod)" in content
    assert "routine-slot-reason" in content
    assert "routine-usage" in content
    assert "How to use:" in content
    assert "Not provided in catalog." in content
    assert "flex-wrap: wrap;" in content
    assert "overflow-wrap: anywhere;" in content
    assert "escapeHtml(usageText)" in content
    assert "escapeHtml(slotInfo.text)" in content


def test_routine_card_slot_reasons_and_usage_instructions_behavior():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not available in environment")

    content = RECOMMENDATIONS_HTML.read_text(encoding="utf-8")
    start = content.index("function resolveSlotSelectionReason(prod, routineSlot)")
    end = content.index("async function runAdaptiveRecommendation()")
    snippet = content[start:end]

    script = f"""
const assert = require('assert');

function escapeHtml(value) {{
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}}
function formatSupportingFactors() {{ return ''; }}
const document = {{
  createElement() {{ return {{ style: {{ cssText: '' }}, innerHTML: '' }}; }},
}};

{snippet}

// 1. AM Sunscreen category reason
const sunReason = resolveSlotSelectionReason({{
  name: 'Beauty of Joseon Relief Sun SPF50+ PA++++',
  categoryName: 'Sunscreen',
  description: 'Organic chemical sunscreen formulated with rice extract',
}}, 'AM');
assert.strictEqual(sunReason.isAvailable, true);
assert.ok(sunReason.text.includes('Sunscreen category'));

// 2. AM explicit primary term
const amCleanser = resolveSlotSelectionReason({{
  name: 'COSRX Low pH Good Morning Gel Cleanser',
  categoryName: 'Cleanser',
  description: 'Mild acidic gel cleanser',
}}, 'AM');
assert.strictEqual(amCleanser.isAvailable, true);
assert.ok(amCleanser.text.includes('Good Morning'));

// 3. AM secondary daytime term
const amMoist = resolveSlotSelectionReason({{
  name: 'Neutrogena Hydro Boost Water Gel',
  categoryName: 'Moisturizer',
  description: 'Oil-free hyaluronic acid water gel moisturizer',
}}, 'AM');
assert.strictEqual(amMoist.isAvailable, true);
assert.ok(amMoist.text.includes('water gel'));

// 4. PM explicit primary term
const pmMoist = resolveSlotSelectionReason({{
  name: 'CeraVe PM Facial Moisturizing Lotion',
  categoryName: 'Moisturizer',
  description: 'Lightweight night facial moisturizing lotion with ceramides',
}}, 'PM');
assert.strictEqual(pmMoist.isAvailable, true);
assert.ok(pmMoist.text.includes('PM'));
assert.ok(pmMoist.text.includes('night'));

// 5. PM exfoliant term (readable label, no truncated word)
const pmSerum = resolveSlotSelectionReason({{
  name: 'Minimalist Salicylic Acid 2% Serum',
  categoryName: 'Serum',
  description: 'Exfoliating BHA serum with 2% Salicylic Acid',
}}, 'PM');
assert.strictEqual(pmSerum.isAvailable, true);
assert.ok(pmSerum.text.includes('salicylic'));
assert.ok(pmSerum.text.includes('exfoliating'));

// 6. Missing slot metadata falls back gracefully without inventing advice
const unknownSlot = resolveSlotSelectionReason({{
  name: 'Generic Product',
  categoryName: 'Cleanser',
  description: 'Basic formula',
}}, 'PM');
assert.strictEqual(unknownSlot.isAvailable, false);
assert.ok(unknownSlot.text.includes('No explicit PM slot metadata'));

// 7. usage_instructions supports snake_case, camelCase, whitespace/null handling
assert.strictEqual(getProductUsageInstructions({{ usage_instructions: '  Apply 2 drops  ' }}), 'Apply 2 drops');
assert.strictEqual(getProductUsageInstructions({{ usageInstructions: 'Wash gently' }}), 'Wash gently');
assert.strictEqual(getProductUsageInstructions({{ usage_instructions: '   ' }}), '');
assert.strictEqual(getProductUsageInstructions({{ usage_instructions: null }}), '');
assert.strictEqual(getProductUsageInstructions({{}}), '');

// 8. Rendered card HTML escapes usage_instructions and shows missing fallback cleanly
const cards = [];
const container = {{ innerHTML: '', appendChild(el) {{ cards.push(el); }} }};
renderItems([
  {{
    product: {{
      id: 1,
      name: 'CeraVe PM Facial Moisturizing Lotion',
      category_name: 'Moisturizer',
      description: 'Lightweight night lotion',
      usage_instructions: 'Apply <evenly> at night',
    }},
    match_score: 50,
    match_reason: 'Universally suitable',
  }},
  {{
    product: {{
      id: 2,
      name: 'Generic Cleanser',
      categoryName: 'Cleanser',
      description: 'Basic formula',
    }},
    matchScore: 40,
    matchReason: '',
  }},
], container, 'PM');

assert.strictEqual(cards.length, 2);
// Sorted by routine category order: Cleanser (Step 1) before Moisturizer (Step 2)
assert.ok(cards[0].innerHTML.includes('Step 1 • Cleanser'));
assert.ok(cards[0].innerHTML.includes('No explicit PM slot metadata'));
assert.ok(cards[0].innerHTML.includes('Not provided in catalog.'));
assert.ok(cards[0].innerHTML.includes('/products.html?productId=2'));
assert.ok(cards[1].innerHTML.includes('Step 2 • Moisturizer'));
assert.ok(cards[1].innerHTML.includes('Why PM:'));
assert.ok(cards[1].innerHTML.includes('Apply &lt;evenly&gt; at night'));
assert.ok(!cards[1].innerHTML.includes('<evenly>'));

console.log('ALL_ROUTINE_CARDS_UI_OK');
"""
    proc = subprocess.run([node, "-e", script], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "ALL_ROUTINE_CARDS_UI_OK" in proc.stdout
