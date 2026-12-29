import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


def test_choose_photo_focus_markup_and_listeners():
    """Verify hash focus helper handles initial load, load completion, hashchange, and focus-visible styling."""
    html = DASHBOARD_HTML.read_text(encoding="utf-8")

    assert 'id="facial-skin-analysis"' in html
    assert 'id="btn-choose-photo"' in html
    assert "scroll-margin-top: 90px" in html
    assert "#btn-choose-photo:focus-visible" in html
    assert "function focusFacialAnalysisSection()" in html
    assert "window.addEventListener('DOMContentLoaded', focusFacialAnalysisSection);" in html
    assert "window.addEventListener('load', focusFacialAnalysisSection);" in html
    assert "window.addEventListener('hashchange', focusFacialAnalysisSection);" in html
    assert "chooseBtn.focus({ preventScroll: true });" in html
    assert "backdrop-filter" not in html


def test_choose_photo_focus_behavior_direct_load_and_hashchange():
    """Verify focusFacialAnalysisSection focuses #btn-choose-photo after scroll on load and hashchange."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not available in environment")

    html = DASHBOARD_HTML.read_text(encoding="utf-8")
    match = re.search(
        r"(let facialAnalysisHighlightTimer = null;[\s\S]*?window\.addEventListener\('hashchange', focusFacialAnalysisSection\);)",
        html,
    )
    assert match is not None
    snippet = match.group(1)

    node_code = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');

const listeners = {};
const rafQueue = [];
const timeoutQueue = [];
let clearedTimers = 0;
let scrollCalls = 0;
let focusCalls = [];
let activeElement = 'BODY';

const section = {
  style: { borderColor: '' },
  scrollIntoView(opts) {
    scrollCalls += 1;
    assert.equal(opts.behavior, 'auto');
    assert.equal(opts.block, 'start');
  },
};
const chooseBtn = {
  disabled: false,
  focus(opts) {
    focusCalls.push(opts);
    activeElement = 'btn-choose-photo';
  },
};

const ctx = {
  window: {
    location: { hash: '' },
    addEventListener(type, fn) { listeners[type] = fn; },
  },
  document: {
    getElementById(id) {
      if (id === 'facial-skin-analysis') return section;
      if (id === 'btn-choose-photo') return chooseBtn;
      return null;
    },
  },
  requestAnimationFrame(fn) { rafQueue.push(fn); },
  setTimeout(fn, delay) {
    const id = timeoutQueue.length + 1;
    timeoutQueue.push({ id, fn, delay, cleared: false });
    return id;
  },
  clearTimeout(id) {
    const found = timeoutQueue.find((t) => t.id === id);
    if (found) found.cleared = true;
    clearedTimers += 1;
  },
  console,
};

vm.createContext(ctx);
vm.runInContext(%s, ctx);

// 1. Without matching hash -> no scroll, no focus, no highlight
assert.equal(scrollCalls, 0);
assert.equal(focusCalls.length, 0);
assert.equal(section.style.borderColor, '');

// 2. Direct load with #facial-skin-analysis -> focuses immediately and after rAF + tick (surviving browser reset)
ctx.window.location.hash = '#facial-skin-analysis';
assert.equal(ctx.focusFacialAnalysisSection(), true);
assert.equal(section.style.borderColor, '#10B981');
assert.equal(activeElement, 'btn-choose-photo');

// Simulate browser resetting activeElement to BODY before load/rAF completes
activeElement = 'BODY';
rafQueue.splice(0).forEach((fn) => fn());
assert.equal(activeElement, 'btn-choose-photo');

activeElement = 'BODY';
timeoutQueue.filter((t) => !t.cleared && t.delay === 0).forEach((t) => t.fn());
assert.equal(activeElement, 'btn-choose-photo');

// 3. Post-load hashchange resets highlight timer cleanly and re-focuses button
activeElement = 'BODY';
listeners.hashchange();
assert.ok(clearedTimers >= 1);
assert.equal(activeElement, 'btn-choose-photo');
assert.ok(focusCalls.every((c) => c && c.preventScroll === true));

// 4. Highlight clears after 2500ms timeout
const latestHighlight = timeoutQueue.filter((t) => !t.cleared && t.delay === 2500).pop();
assert.ok(latestHighlight);
latestHighlight.fn();
assert.equal(section.style.borderColor, '');

// 5. Navigating away to another hash stops scheduled focus from hijacking
ctx.window.location.hash = '#other';
activeElement = 'BODY';
rafQueue.splice(0).forEach((fn) => fn());
assert.equal(activeElement, 'BODY');

console.log('CHOOSE_PHOTO_FOCUS_OK');
""" % json.dumps(snippet)

    proc = subprocess.run(["node"], input=node_code, capture_output=True, text=True, encoding="utf-8", check=False)
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "CHOOSE_PHOTO_FOCUS_OK" in proc.stdout
