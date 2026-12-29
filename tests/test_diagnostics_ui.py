import json
import shutil
import subprocess
from pathlib import Path

import pytest


def _extract_js_helper() -> str:
    html_path = Path(__file__).resolve().parent.parent / "static" / "recommendations.html"
    content = html_path.read_text(encoding="utf-8")
    start = content.index("function resolveContradictionDiagnostics(breakdown)")
    end = content.index("function displayAdaptiveDiagnostics(result)")
    return content[start:end]


def test_recommendations_html_displays_quantitative_contradiction_fields():
    html_path = Path(__file__).resolve().parent.parent / "static" / "recommendations.html"
    content = html_path.read_text(encoding="utf-8")

    assert 'id="evConflictVal"' in content
    assert 'id="evContradictionScore"' in content
    assert 'id="evConsistencyFactor"' in content
    assert 'id="evConflictDesc"' in content

    fn_start = content.index("function displayAdaptiveDiagnostics(result)")
    fn_end = content.index("async function loadRecHistory()")
    fn_body = content[fn_start:fn_end]
    assert "resolveContradictionDiagnostics(breakdown)" in fn_body
    assert "evContradictionScore" in fn_body
    assert "evConsistencyFactor" in fn_body
    assert "conflictInfo.label" in fn_body
    assert "conflictInfo.cScoreText" in fn_body
    assert "conflictInfo.phiText" in fn_body


def test_contradiction_diagnostics_states_and_missing_values():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js runtime not available for executing JS diagnostics helper")

    helper_js = _extract_js_helper()
    cases = [
        {
            "name": "no_contradiction",
            "input": {"isContradictory": False, "contradictionScore": 0.0, "consistencyFactor": 1.0},
            "state": "none",
            "label": "No Contradiction",
            "cScoreText": "0.0000",
            "phiText": "1.0000",
        },
        {
            "name": "partial_case_b_flag_false",
            "input": {"isContradictory": False, "contradictionScore": 0.5556, "consistencyFactor": 0.8333},
            "state": "partial",
            "label": "Partial Contradiction",
            "cScoreText": "0.5556",
            "phiText": "0.8333",
        },
        {
            "name": "partial_case_a_flag_true",
            "input": {"isContradictory": True, "contradictionScore": 0.3333, "consistencyFactor": 0.9},
            "state": "partial",
            "label": "Partial Contradiction",
            "cScoreText": "0.3333",
            "phiText": "0.9000",
        },
        {
            "name": "strong_threshold_0_80",
            "input": {"isContradictory": True, "contradictionScore": 0.8, "consistencyFactor": 0.76},
            "state": "strong",
            "label": "Strong Contradiction",
            "cScoreText": "0.8000",
            "phiText": "0.7600",
        },
        {
            "name": "strong_max_1_00",
            "input": {"isContradictory": True, "contradictionScore": 1.0, "consistencyFactor": 0.7},
            "state": "strong",
            "label": "Strong Contradiction",
            "cScoreText": "1.0000",
            "phiText": "0.7000",
        },
        {
            "name": "snake_case_partial",
            "input": {"is_contradictory": False, "contradiction_score": 0.4, "consistency_factor": 0.88},
            "state": "partial",
            "label": "Partial Contradiction",
            "cScoreText": "0.4000",
            "phiText": "0.8800",
        },
        {
            "name": "missing_all_fields",
            "input": {},
            "state": "unavailable",
            "label": "Unavailable",
            "cScoreText": "N/A",
            "phiText": "N/A",
        },
        {
            "name": "null_breakdown",
            "input": None,
            "state": "unavailable",
            "label": "Unavailable",
            "cScoreText": "N/A",
            "phiText": "N/A",
        },
        {
            "name": "invalid_strings_and_booleans",
            "input": {"contradictionScore": "", "consistencyFactor": "bad", "isContradictory": False},
            "state": "unavailable",
            "label": "Unavailable",
            "cScoreText": "N/A",
            "phiText": "N/A",
        },
        {
            "name": "missing_phi_with_partial_c",
            "input": {"contradictionScore": 0.5, "isContradictory": False},
            "state": "partial",
            "label": "Partial Contradiction",
            "cScoreText": "0.5000",
            "phiText": "N/A",
        },
        {
            "name": "missing_c_with_partial_phi",
            "input": {"consistencyFactor": 0.85, "isContradictory": False},
            "state": "partial",
            "label": "Partial Contradiction",
            "cScoreText": "N/A",
            "phiText": "0.8500",
        },
        {
            "name": "legacy_boolean_only_true",
            "input": {"isContradictory": True},
            "state": "strong",
            "label": "Strong Contradiction",
            "cScoreText": "N/A",
            "phiText": "N/A",
        },
    ]

    script = (
        helper_js
        + "\nconst cases = "
        + json.dumps(cases)
        + ";\nconst out = cases.map(c => ({ name: c.name, res: resolveContradictionDiagnostics(c.input) }));"
        + "\nconsole.log(JSON.stringify(out));"
    )
    proc = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    results = {row["name"]: row["res"] for row in json.loads(proc.stdout)}

    for c in cases:
        actual = results[c["name"]]
        assert actual["state"] == c["state"], f"{c['name']}: {actual}"
        assert actual["label"] == c["label"], f"{c['name']}: {actual}"
        assert actual["cScoreText"] == c["cScoreText"], f"{c['name']}: {actual}"
        assert actual["phiText"] == c["phiText"], f"{c['name']}: {actual}"
        assert "NaN" not in actual["cScoreText"]
        assert "NaN" not in actual["phiText"]
        if c["state"] == "partial":
            assert actual["label"] != "No Contradiction"
            assert "aligned" not in actual["label"].lower()
