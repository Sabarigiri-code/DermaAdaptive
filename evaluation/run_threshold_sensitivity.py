"""
Step 6 (R2.3 & R1.1): Reproducible Threshold Sensitivity Analysis
Evaluates the four-state adaptation thresholds (0.75, 0.50, 0.30) under
justified perturbations (+-0.05 and +-0.10) across:
  Part A: The 7 synthetic benchmark scenarios (S1-S7 from Manuscript Table II)
  Part B: 6 explicit threshold-boundary cases (B1-B6 around 0.75, 0.50, 0.30)
"""

import os
import sys
import csv
import json
from typing import Dict, List, Tuple

sys.path.insert(0, os.path.abspath("."))

from app.adaptive_engine import (
    HIGH_RELIABILITY_THRESHOLD,
    MEDIUM_RELIABILITY_THRESHOLD,
    MINIMUM_RELIABILITY_THRESHOLD,
)

SCENARIOS_7 = [
    {"id": "S1", "R": 0.9850, "Delta": 40.0, "desc": "Strong consistent"},
    {"id": "S2", "R": 0.5700, "Delta": 15.0, "desc": "Incomplete history"},
    {"id": "S3", "R": 0.6265, "Delta": 25.0, "desc": "Missing environment"},
    {"id": "S4", "R": 0.3725, "Delta": 15.0, "desc": "Sparse usage/feedback"},
    {"id": "S5", "R": 0.6149, "Delta": 40.0, "desc": "Contradictory evidence"},
    {"id": "S6", "R": 0.1050, "Delta": 20.0, "desc": "Very low evidence"},
    {"id": "S7", "R": 0.9000, "Delta": 30.0, "desc": "Strong (lower uniform)"},
]

BOUNDARY_CASES_6 = [
    {"id": "B1", "R": 0.7500, "Delta": 20.0, "desc": "Exact HIGH boundary (0.7500)"},
    {"id": "B2", "R": 0.7490, "Delta": 20.0, "desc": "Just below HIGH (0.7490)"},
    {"id": "B3", "R": 0.5000, "Delta": 20.0, "desc": "Exact MEDIUM boundary (0.5000)"},
    {"id": "B4", "R": 0.4990, "Delta": 20.0, "desc": "Just below MEDIUM (0.4990)"},
    {"id": "B5", "R": 0.3000, "Delta": 20.0, "desc": "Exact LOW boundary (0.3000)"},
    {"id": "B6", "R": 0.2990, "Delta": 20.0, "desc": "Just below LOW (0.2990)"},
]

THRESHOLD_CONFIGS: Dict[str, Tuple[float, float, float]] = {
    "Baseline (0.75,0.50,0.30)": (
        HIGH_RELIABILITY_THRESHOLD,
        MEDIUM_RELIABILITY_THRESHOLD,
        MINIMUM_RELIABILITY_THRESHOLD,
    ),
    "Strict+0.05 (0.80,0.55,0.35)": (0.80, 0.55, 0.35),
    "Relaxed-0.05 (0.70,0.45,0.25)": (0.70, 0.45, 0.25),
    "Strict+0.10 (0.85,0.60,0.40)": (0.85, 0.60, 0.40),
    "Relaxed-0.10 (0.65,0.40,0.20)": (0.65, 0.40, 0.20),
}

STATE_ORDER = {"INSUFFICIENT": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}


def classify(r: float, t_high: float, t_med: float, t_low: float) -> Tuple[str, float]:
    if r >= t_high:
        return "HIGH", 1.00
    if r >= t_med:
        return "MEDIUM", 0.50
    if r >= t_low:
        return "LOW", 0.20
    return "INSUFFICIENT", 0.00


def evaluate_group(cases: List[Dict], group_name: str) -> Tuple[List[Dict], Dict]:
    base_name = "Baseline (0.75,0.50,0.30)"
    t_b = THRESHOLD_CONFIGS[base_name]
    rows: List[Dict] = []
    summary = {
        cfg: {"retained": 0, "total": len(cases), "retention_pct": 0.0, "max_state_jump": 0, "max_applied_delta_shift": 0.0, "flips": []}
        for cfg in THRESHOLD_CONFIGS
    }

    for c in cases:
        st_b, a_b = classify(c["R"], *t_b)
        applied_b = round(a_b * c["Delta"], 2)
        row = {
            "group": group_name,
            "id": c["id"],
            "R": c["R"],
            "proposed_delta": c["Delta"],
            "baseline_state": st_b,
            "baseline_A": a_b,
            "baseline_applied": applied_b,
        }
        for cfg_name, thresholds in THRESHOLD_CONFIGS.items():
            st, a = classify(c["R"], *thresholds)
            applied = round(a * c["Delta"], 2)
            jump = abs(STATE_ORDER[st] - STATE_ORDER[st_b])
            d_shift = round(abs(applied - applied_b), 2)

            row[f"{cfg_name}_state"] = st
            row[f"{cfg_name}_A"] = a
            row[f"{cfg_name}_applied"] = applied

            if st == st_b:
                summary[cfg_name]["retained"] += 1
            else:
                summary[cfg_name]["flips"].append(f"{c['id']}: {st_b}->{st}")
            summary[cfg_name]["max_state_jump"] = max(summary[cfg_name]["max_state_jump"], jump)
            summary[cfg_name]["max_applied_delta_shift"] = max(summary[cfg_name]["max_applied_delta_shift"], d_shift)

        rows.append(row)

    for cfg_name, info in summary.items():
        info["retention_pct"] = round(100.0 * info["retained"] / info["total"], 2)

    return rows, summary


def build_grid_101() -> List[Dict]:
    """101-point uniform grid sweep across [0.00, 1.00] in steps of 0.01."""
    return [
        {"id": f"G{i:03d}", "R": round(i * 0.01, 2), "Delta": 20.0, "desc": f"Grid point {i * 0.01:.2f}"}
        for i in range(101)
    ]


def compute_combined_retention(summary: Dict) -> Dict:
    """Computes combined retention across the 4 non-baseline perturbation configs."""
    perturbs = [k for k in summary if not k.startswith("Baseline")]
    total_retained = sum(summary[k]["retained"] for k in perturbs)
    total_evals = sum(summary[k]["total"] for k in perturbs)
    max_jump = max(summary[k]["max_state_jump"] for k in perturbs)
    return {
        "combined_retained": total_retained,
        "combined_total": total_evals,
        "combined_retention_pct": round(100.0 * total_retained / total_evals, 2),
        "max_state_jump": max_jump,
    }


def main():
    rows_7, sum_7 = evaluate_group(SCENARIOS_7, "Benchmark_7")
    rows_b, sum_b = evaluate_group(BOUNDARY_CASES_6, "Boundary_6")
    rows_g, sum_g = evaluate_group(build_grid_101(), "Grid_101")
    all_rows = rows_7 + rows_b + rows_g

    comb_7 = compute_combined_retention(sum_7)
    comb_b = compute_combined_retention(sum_b)
    comb_g = compute_combined_retention(sum_g)

    os.makedirs("evaluation", exist_ok=True)
    csv_path = "evaluation/threshold_sensitivity_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        writer.writeheader()
        writer.writerows(all_rows)

    # Compact summary for Grid_101 in JSON (omit verbose 101-item flip lists in summary? keep exact counts & flip counts)
    json_path = "evaluation/threshold_sensitivity_results.json"
    out = {
        "benchmark_7": {"rows": rows_7, "summary": sum_7, "combined": comb_7},
        "boundary_6": {"rows": rows_b, "summary": sum_b, "combined": comb_b},
        "grid_101": {"rows": rows_g, "summary": sum_g, "combined": comb_g},
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)

    print("=== PART A: BENCHMARK 7 SCENARIOS ===")
    for cfg, info in sum_7.items():
        print(f"{cfg}: {info['retained']}/{info['total']} ({info['retention_pct']}%), max_jump={info['max_state_jump']}, max_dS_shift={info['max_applied_delta_shift']}, flips={info['flips']}")
    print(f"Combined (4 perturbations): {comb_7['combined_retained']}/{comb_7['combined_total']} ({comb_7['combined_retention_pct']}%), max_jump={comb_7['max_state_jump']}")

    print("\n=== PART B: BOUNDARY STRESS CASES (B1-B6) ===")
    for cfg, info in sum_b.items():
        print(f"{cfg}: {info['retained']}/{info['total']} ({info['retention_pct']}%), max_jump={info['max_state_jump']}, max_dS_shift={info['max_applied_delta_shift']}, flips={info['flips']}")
    print(f"Combined (4 perturbations): {comb_b['combined_retained']}/{comb_b['combined_total']} ({comb_b['combined_retention_pct']}%), max_jump={comb_b['max_state_jump']}")

    print("\n=== PART C: 101-POINT UNIFORM [0.00, 1.00] GRID SWEEP ===")
    for cfg, info in sum_g.items():
        print(f"{cfg}: {info['retained']}/{info['total']} ({info['retention_pct']}%), flips_count={len(info['flips'])}, max_jump={info['max_state_jump']}, max_dS_shift={info['max_applied_delta_shift']}")
    print(f"Combined (4 perturbations): {comb_g['combined_retained']}/{comb_g['combined_total']} ({comb_g['combined_retention_pct']}%), max_jump={comb_g['max_state_jump']}")


if __name__ == "__main__":
    main()
