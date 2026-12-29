"""
Step 5 (R1.1): Reproducible Weight Justification & Sensitivity Analysis
Evaluates the effect of alternative normalized weight vectors (sum = 1.00)
against the baseline REL-CAS configuration (0.30, 0.25, 0.15, 0.15, 0.15)
across the seven synthetic scenarios matching Manuscript Table II.
"""

import os
import sys
import csv
import json
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.abspath("."))

from app.adaptive_engine import (
    WEIGHT_CURRENT_EVIDENCE,
    WEIGHT_HISTORY_EVIDENCE,
    WEIGHT_ENV_EVIDENCE,
    WEIGHT_USAGE_EVIDENCE,
    WEIGHT_FEEDBACK_EVIDENCE,
    HIGH_RELIABILITY_THRESHOLD,
    MEDIUM_RELIABILITY_THRESHOLD,
    MINIMUM_RELIABILITY_THRESHOLD,
    evaluate_reliability_gate,
)

# Exact scenario evidence vectors matching Manuscript Table II R-values
SCENARIOS = [
    {"id": "S1", "label": "Strong, consistent", "Ec": 0.95, "Eh": 1.00, "Ee": 1.00, "Eu": 1.00, "Ef": 1.00, "Phi_c": 1.00, "Delta": 40.0},
    {"id": "S2", "label": "Incomplete history", "Ec": 0.90, "Eh": 0.00, "Ee": 1.00, "Eu": 0.50, "Ef": 0.50, "Phi_c": 1.00, "Delta": 15.0},
    {"id": "S3", "label": "Missing environment", "Ec": 0.88, "Eh": 0.70, "Ee": 0.00, "Eu": 0.75, "Ef": 0.50, "Phi_c": 1.00, "Delta": 25.0},
    {"id": "S4", "label": "Sparse usage/feedback", "Ec": 0.60, "Eh": 0.35, "Ee": 0.70, "Eu": 0.00, "Ef": 0.00, "Phi_c": 1.00, "Delta": 15.0},
    {"id": "S5", "label": "Contradictory evidence", "Ec": 0.92, "Eh": 1.00, "Ee": 0.85, "Eu": 0.75, "Ef": 0.75, "Phi_c": 0.70, "Delta": 40.0},
    {"id": "S6", "label": "Very low evidence", "Ec": 0.35, "Eh": 0.00, "Ee": 0.00, "Eu": 0.00, "Ef": 0.00, "Phi_c": 1.00, "Delta": 20.0},
    {"id": "S7", "label": "Strong (lower uniform)", "Ec": 0.90, "Eh": 0.90, "Ee": 0.90, "Eu": 0.90, "Ef": 0.90, "Phi_c": 1.00, "Delta": 30.0},
]

WEIGHT_CONFIGS: Dict[str, Tuple[float, float, float, float, float]] = {
    "Baseline (0.30,0.25,0.15,0.15,0.15)": (
        WEIGHT_CURRENT_EVIDENCE,
        WEIGHT_HISTORY_EVIDENCE,
        WEIGHT_ENV_EVIDENCE,
        WEIGHT_USAGE_EVIDENCE,
        WEIGHT_FEEDBACK_EVIDENCE,
    ),
    "Equal (0.20,0.20,0.20,0.20,0.20)": (0.20, 0.20, 0.20, 0.20, 0.20),
    "Current+0.05 (0.35,0.25,0.133,0.133,0.134)": (0.35, 0.25, 0.1333, 0.1333, 0.1334),
    "History+0.05 (0.25,0.30,0.15,0.15,0.15)": (0.25, 0.30, 0.15, 0.15, 0.15),
    "Feedback+0.10 (0.25,0.20,0.15,0.15,0.25)": (0.25, 0.20, 0.15, 0.15, 0.25),
    "Context-Balanced (0.25,0.20,0.20,0.175,0.175)": (0.25, 0.20, 0.20, 0.175, 0.175),
}


def score_to_state(r: float) -> str:
    if r >= HIGH_RELIABILITY_THRESHOLD:
        return "HIGH"
    if r >= MEDIUM_RELIABILITY_THRESHOLD:
        return "MEDIUM"
    if r >= MINIMUM_RELIABILITY_THRESHOLD:
        return "LOW"
    return "INSUFFICIENT"


def run_weight_sensitivity() -> Dict:
    for name, w in WEIGHT_CONFIGS.items():
        assert abs(sum(w) - 1.0) < 1e-6, f"Weights must sum to 1.0: {name}"

    rows: List[Dict] = []
    summary = {cfg: {"matches_baseline": 0, "max_abs_r_diff": 0.0, "flips": []} for cfg in WEIGHT_CONFIGS}

    baseline_name = list(WEIGHT_CONFIGS.keys())[0]
    w_base = WEIGHT_CONFIGS[baseline_name]

    for sc in SCENARIOS:
        ev = (sc["Ec"], sc["Eh"], sc["Ee"], sc["Eu"], sc["Ef"])
        r_base = round(sum(wi * ei for wi, ei in zip(w_base, ev)) * sc["Phi_c"], 4)
        st_base = score_to_state(r_base)
        _, a_base, _ = evaluate_reliability_gate(r_base, "STABLE", has_previous_rec=True)

        row = {
            "scenario": sc["id"],
            "baseline_R": r_base,
            "baseline_state": st_base,
            "baseline_A": a_base,
        }

        for cfg_name, w in WEIGHT_CONFIGS.items():
            r_val = round(sum(wi * ei for wi, ei in zip(w, ev)) * sc["Phi_c"], 4)
            st_val = score_to_state(r_val)
            _, a_val, _ = evaluate_reliability_gate(r_val, "STABLE", has_previous_rec=True)
            diff = round(abs(r_val - r_base), 4)

            row[f"{cfg_name}_R"] = r_val
            row[f"{cfg_name}_state"] = st_val
            row[f"{cfg_name}_A"] = a_val

            if st_val == st_base:
                summary[cfg_name]["matches_baseline"] += 1
            else:
                summary[cfg_name]["flips"].append(f"{sc['id']}: {st_base}({r_base})->{st_val}({r_val})")
            summary[cfg_name]["max_abs_r_diff"] = max(summary[cfg_name]["max_abs_r_diff"], diff)

        rows.append(row)

    os.makedirs("evaluation", exist_ok=True)
    csv_path = "evaluation/weight_sensitivity_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    json_path = "evaluation/weight_sensitivity_results.json"
    out = {"scenarios": rows, "summary": summary}
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    print("=== WEIGHT SENSITIVITY TABLE ===")
    for r in rows:
        print(f"{r['scenario']}: Base={r['baseline_R']:.4f} ({r['baseline_state']})")
        for cfg_name in list(WEIGHT_CONFIGS.keys())[1:]:
            print(f"    {cfg_name}: R={r[cfg_name+'_R']:.4f} ({r[cfg_name+'_state']})")
    print("\n=== SUMMARY ===")
    for cfg_name, info in summary.items():
        print(f"{cfg_name}: {info['matches_baseline']}/7 match, max|dR|={info['max_abs_r_diff']:.4f}, flips={info['flips']}")
    return out


if __name__ == "__main__":
    run_weight_sensitivity()
