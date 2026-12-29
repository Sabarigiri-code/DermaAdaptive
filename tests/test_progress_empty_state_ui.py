import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def test_progress_empty_state_zero_and_existing_analysis_states():
    """Verify 0-analysis users never see BASELINE ESTABLISHED while 1+ analysis displays stay unchanged."""
    html = DASHBOARD_HTML.read_text(encoding="utf-8")

    # Initial static badge before fetch completes does not prematurely claim "Baseline Active"
    assert 'id="progress-status-badge" class="badge badge-blue">Baseline Active</span>' not in html
    assert 'id="progress-status-badge" class="badge badge-blue">Checking...</span>' in html
    assert "No baseline yet — upload and analyze a photo to establish one." in html
    assert "NO BASELINE YET" in html
    assert "Baseline record active. Complete a second analysis to view delta percentages." in html

    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not available in environment")

    fn_match = re.search(
        r"(async function loadProgress\(\)\s*\{[\s\S]*?catch \(err\) \{\s*console\.error\('Failed to load progress:', err\);\s*\}\s*\})",
        html,
    )
    assert fn_match is not None
    fn_src = fn_match.group(1)

    node_code = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

function makeEl() {
  return { innerText: '', innerHTML: '', className: '' };
}

const elements = {
  'progress-message': makeEl(),
  'progress-status-badge': makeEl(),
  'deltas-grid': makeEl(),
  'history-timeline': makeEl(),
};

let nextResponse = null;
const ctx = {
  document: { getElementById(id) { return elements[id] || null; } },
  api: { async get() { return { data: nextResponse }; } },
  escapeHtml(v) { return String(v ?? ''); },
  parseApiDate(v) { return new Date(v || 0); },
  getImageQualityMeta(score, explicitLabel) {
    const label = explicitLabel || (Number(score) >= 75 ? 'HIGH' : (Number(score) >= 50 ? 'MEDIUM' : 'LOW'));
    return { label, cls: label === 'HIGH' ? 'badge-green' : (label === 'MEDIUM' ? 'badge-orange' : 'badge-red') };
  },
  console: { error() {} },
  Number, Array, Boolean, String, Date,
};

vm.createContext(ctx);
vm.runInContext(__FN_SRC__, ctx);

(async () => {
  // 1. Zero analyses (even when DTO defaults overallStatus to 'baseline_established')
  nextResponse = {
    hasData: false,
    analysisCount: 0,
    overallStatus: 'baseline_established',
    deltas: [],
    historyPoints: [],
    message: 'No skin analyses recorded yet. Upload a facial image to start longitudinal tracking.',
  };
  await ctx.loadProgress();
  assert.equal(elements['progress-status-badge'].innerText, 'NO BASELINE YET');
  assert.equal(elements['progress-status-badge'].className, 'badge badge-blue');
  assert.doesNotMatch(elements['progress-status-badge'].innerText, /BASELINE ESTABLISHED/i);
  assert.match(elements['deltas-grid'].innerHTML, /No baseline yet — upload and analyze a photo to establish one\./);
  assert.doesNotMatch(elements['deltas-grid'].innerHTML, /Baseline record active/i);
  assert.match(elements['history-timeline'].innerHTML, /No historical analyses recorded\./);

  // 2. Exactly 1 analysis -> existing baseline display preserved verbatim
  nextResponse = {
    hasData: true,
    analysisCount: 1,
    overallStatus: 'baseline_established',
    deltas: [],
    historyPoints: [
      { analysis_id: 1, date: '2026-12-22T00:00:00Z', skin_type: 'oily', quality_score: 88.5, features: { hydration: 0.42, redness: 0.35 }, photo_status: 'missing' },
    ],
    message: 'Baseline established. Additional analyses will unlock delta tracking and trend comparison.',
  };
  await ctx.loadProgress();
  assert.equal(elements['progress-status-badge'].innerText, 'BASELINE ESTABLISHED');
  assert.equal(elements['progress-status-badge'].className, 'badge badge-blue');
  assert.match(elements['deltas-grid'].innerHTML, /Baseline record active\. Complete a second analysis to view delta percentages\./);
  assert.match(elements['history-timeline'].innerHTML, /Analysis #1/);

  // 3. 2+ analyses with deltas -> existing improved badge & delta cards preserved
  nextResponse = {
    hasData: true,
    analysisCount: 2,
    overallStatus: 'improved',
    deltas: [
      { featureName: 'hydration', baselineValue: 0.42, currentValue: 0.55, delta: 0.13, direction: 'increased' },
    ],
    historyPoints: [
      { analysis_id: 1, date: '2026-12-21T00:00:00Z', skin_type: 'oily', quality_score: 88.5, features: { hydration: 0.42, redness: 0.35 }, photo_status: 'deleted' },
      { analysis_id: 2, date: '2026-12-22T00:00:00Z', skin_type: 'oily', quality_score: 90.0, features: { hydration: 0.55, redness: 0.30 }, photo_status: 'in_memory' },
    ],
    message: 'Longitudinal evaluation across 1 days across 2 analyses.',
  };
  await ctx.loadProgress();
  assert.equal(elements['progress-status-badge'].innerText, 'IMPROVED');
  assert.equal(elements['progress-status-badge'].className, 'badge badge-green');
  assert.match(elements['deltas-grid'].innerHTML, /\+13\.0%/);
  assert.match(elements['history-timeline'].innerHTML, /Analysis #2/);

  console.log('PROGRESS_EMPTY_STATE_OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
""".replace("__FN_SRC__", json.dumps(fn_src))

    proc = subprocess.run(["node"], input=node_code, capture_output=True, text=True, encoding="utf-8", check=False)
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "PROGRESS_EMPTY_STATE_OK" in proc.stdout
