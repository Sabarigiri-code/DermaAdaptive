"""
Step 7 (R1.3): Reproducible Comparative Policy Verification
Evaluates all five representative update policies on identical synthetic inputs
matching Manuscript Table II and Fig. 3 (S1-S7):
  1. Static Policy:               DeltaS = 0.00 * Delta
  2. Ungated Update:              DeltaS = 1.00 * Delta
  3. Fixed-Weight Blend (0.60):   DeltaS = 0.60 * Delta
  4. Continuous Reliability Scale: DeltaS = R * Delta
  5. REL-CAS (Proposed):          DeltaS = A(R) * Delta

Note: These are simplified representative behavioral baselines, NOT replications
of full ML architectures in the literature (consistent with Manuscript Sec. 5.2 & 6.3).
"""

import os
import sys
import csv
import json
from typing import Dict, List

sys.path.insert(0, os.path.abspath("."))

from app.adaptive_engine import (
    WEIGHT_CURRENT_EVIDENCE,
    WEIGHT_HISTORY_EVIDENCE,
    WEIGHT_ENV_EVIDENCE,
    WEIGHT_USAGE_EVIDENCE,
    WEIGHT_FEEDBACK_EVIDENCE,
    evaluate_reliability_gate,
)

FIXED_BLEND_ALPHA = 0.60

SCENARIOS = [
    {"id": "S1", "label": "Strong, consistent",      "Ec": 0.95, "Eh": 1.00, "Ee": 1.00, "Eu": 1.00, "Ef": 1.00, "Phi_c": 1.00, "Delta": 40.0},
    {"id": "S2", "label": "Incomplete history",      "Ec": 0.90, "Eh": 0.00, "Ee": 1.00, "Eu": 0.50, "Ef": 0.50, "Phi_c": 1.00, "Delta": 15.0},
    {"id": "S3", "label": "Missing environment",     "Ec": 0.88, "Eh": 0.70, "Ee": 0.00, "Eu": 0.75, "Ef": 0.50, "Phi_c": 1.00, "Delta": 25.0},
    {"id": "S4", "label": "Sparse usage/feedback",   "Ec": 0.60, "Eh": 0.35, "Ee": 0.70, "Eu": 0.00, "Ef": 0.00, "Phi_c": 1.00, "Delta": 15.0},
    {"id": "S5", "label": "Contradictory evidence",  "Ec": 0.92, "Eh": 1.00, "Ee": 0.85, "Eu": 0.75, "Ef": 0.75, "Phi_c": 0.70, "Delta": 40.0},
    {"id": "S6", "label": "Very low evidence",       "Ec": 0.35, "Eh": 0.00, "Ee": 0.00, "Eu": 0.00, "Ef": 0.00, "Phi_c": 1.00, "Delta": 20.0},
    {"id": "S7", "label": "Strong (lower uniform)",  "Ec": 0.90, "Eh": 0.90, "Ee": 0.90, "Eu": 0.90, "Ef": 0.90, "Phi_c": 1.00, "Delta": 30.0},
]


def run_comparison() -> List[Dict]:
    rows: List[Dict] = []
    for sc in SCENARIOS:
        raw_r = (
            WEIGHT_CURRENT_EVIDENCE * sc["Ec"]
            + WEIGHT_HISTORY_EVIDENCE * sc["Eh"]
            + WEIGHT_ENV_EVIDENCE * sc["Ee"]
            + WEIGHT_USAGE_EVIDENCE * sc["Eu"]
            + WEIGHT_FEEDBACK_EVIDENCE * sc["Ef"]
        ) * sc["Phi_c"]
        r_score = round(raw_r, 4)
        state, a_rel, _ = evaluate_reliability_gate(r_score, "STABLE", has_previous_rec=True)
        delta = sc["Delta"]

        ds_static = 0.0
        ds_ungated = round(1.00 * delta, 2)
        ds_fixed = round(FIXED_BLEND_ALPHA * delta, 2)
        ds_continuous = round(r_score * delta, 2)
        ds_relcas = round(a_rel * delta, 2)

        rows.append({
            "scenario": sc["id"],
            "condition": sc["label"],
            "R": r_score,
            "state": state,
            "A_R": a_rel,
            "proposed_Delta": delta,
            "Static_0pct": ds_static,
            "Ungated_100pct": ds_ungated,
            "Fixed_60pct": ds_fixed,
            "Continuous_R": ds_continuous,
            "RELCAS_Gated": ds_relcas,
        })

    os.makedirs("evaluation", exist_ok=True)
    csv_path = "evaluation/comparative_policies_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    json_path = "evaluation/comparative_policies_results.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"fixed_blend_alpha": FIXED_BLEND_ALPHA, "scenarios": rows}, f, indent=2)

    print("| Scenario | R | Proposed Delta | Static (0%) | Ungated (100%) | Fixed Blend (60%) | Continuous (R*Delta) | REL-CAS (A(R)*Delta) |")
    print("|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {r['scenario']} | {r['R']:.4f} | +{r['proposed_Delta']:.0f} | "
            f"{r['Static_0pct']:.1f} | {r['Ungated_100pct']:.1f} | {r['Fixed_60pct']:.1f} | "
            f"{r['Continuous_R']:.2f} | {r['RELCAS_Gated']:.1f} |"
        )
    return rows


if __name__ == "__main__":
    run_comparison()
