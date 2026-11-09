"""
Benchmark Comparison: Reference Methods vs. Proposed REL-CAS
Evaluates:
1. Content-Based ML [2] (Vinutha et al., 2024)
2. Neural Collaborative Filtering (NCF) [12] (Manurung & Baizal, 2024)
3. MAFAR [13] (Liu & Shen, 2026)
4. Reliability-Gated Multimodal Fusion (RG-MF) [15] (Furqan et al., 2026)
5. REL-CAS (Proposed Reliability-Gated Longitudinal Adaptive Skincare)

All evaluated under a Common Benchmark Setup across the identical 7 controlled scenarios.
"""

import os
import sys
import csv
import json
import time
import statistics
from decimal import Decimal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Ensure root directory in sys.path
sys.path.insert(0, os.path.abspath("."))

from app.adaptive_engine import (
    calculate_reliability_score,
    evaluate_reliability_gate,
)

# Benchmark Scenarios Definition (Identical to existing audited project testbench)
SCENARIOS = [
    {
        "id": "S1",
        "name": "1. Complete evidence",
        "short_name": "S1: Complete",
        "Ec": 0.95, "Eh": 1.0, "Ee": 1.0, "Eu": 1.0, "Ef": 1.0, "Phi_c": 1.0,
        "S_base": 60.0, "raw_delta": 40.0
    },
    {
        "id": "S2",
        "name": "2. No historical evidence",
        "short_name": "S2: No History",
        "Ec": 0.90, "Eh": 0.0, "Ee": 1.0, "Eu": 0.5, "Ef": 0.5, "Phi_c": 1.0,
        "S_base": 60.0, "raw_delta": 15.0
    },
    {
        "id": "S3",
        "name": "3. Missing environmental evidence",
        "short_name": "S3: Missing Env",
        "Ec": 0.88, "Eh": 0.7, "Ee": 0.0, "Eu": 0.75, "Ef": 0.5, "Phi_c": 1.0,
        "S_base": 60.0, "raw_delta": 25.0
    },
    {
        "id": "S4",
        "name": "4. Sparse usage/feedback evidence",
        "short_name": "S4: Sparse Usage",
        "Ec": 0.60, "Eh": 0.35, "Ee": 0.7, "Eu": 0.0, "Ef": 0.0, "Phi_c": 1.0,
        "S_base": 60.0, "raw_delta": 15.0
    },
    {
        "id": "S5",
        "name": "5. Contradictory evidence",
        "short_name": "S5: Contradiction",
        "Ec": 0.92, "Eh": 1.0, "Ee": 0.85, "Eu": 0.75, "Ef": 0.75, "Phi_c": 0.70,
        "S_base": 60.0, "raw_delta": 40.0
    },
    {
        "id": "S6",
        "name": "6. Very low overall evidence",
        "short_name": "S6: Very Low",
        "Ec": 0.35, "Eh": 0.0, "Ee": 0.0, "Eu": 0.0, "Ef": 0.0, "Phi_c": 1.0,
        "S_base": 60.0, "raw_delta": 0.0
    },
    {
        "id": "S7",
        "name": "7. Strong and consistent evidence",
        "short_name": "S7: Strong/Consistent",
        "Ec": 0.95, "Eh": 1.0, "Ee": 1.0, "Eu": 1.0, "Ef": 1.0, "Phi_c": 1.0,
        "S_base": 60.0, "raw_delta": 40.0
    }
]

# Baseline Method Implementations

def eval_content_based_ml(scenario: dict) -> dict:
    """
    [2] Content-Based ML (Vinutha et al., 2024):
    Static feature matching; does not support dynamic longitudinal updating.
    Delta S = 0.0 across update cycles; Final Score = S_base.
    """
    S_base = scenario["S_base"]
    delta_s = 0.0
    final_score = S_base + delta_s
    return {
        "method": "Content-Based ML [2]",
        "adaptation_factor": 0.0,
        "delta_s": delta_s,
        "final_score": final_score
    }

def eval_ncf(scenario: dict) -> dict:
    """
    [12] Neural Collaborative Filtering (Manurung & Baizal, 2024):
    Un-gated collaborative neural scoring: y_ui = f(P^T v_u, Q^T v_i).
    Applies full un-gated shift whenever new interaction signals occur (A = 1.0).
    Lacks reliability gating or contradiction penalization.
    """
    S_base = scenario["S_base"]
    raw_delta = scenario["raw_delta"]
    A = 1.00
    delta_s = A * raw_delta
    final_score = S_base + delta_s
    return {
        "method": "NCF [12]",
        "adaptation_factor": A,
        "delta_s": delta_s,
        "final_score": final_score
    }

def eval_mafar(scenario: dict, alpha: float = 0.60) -> dict:
    """
    [13] MAFAR (Liu & Shen, 2026):
    Multisource Adaptive Fusion: A_mod = alpha * S_learn + (1 - alpha) * U_sens.
    Fixed/attention multi-source blend parameter alpha = 0.60.
    Does not modulate alpha based on missing channels or contradiction.
    """
    S_base = scenario["S_base"]
    raw_delta = scenario["raw_delta"]
    delta_s = alpha * raw_delta
    final_score = S_base + delta_s
    return {
        "method": "MAFAR [13]",
        "adaptation_factor": alpha,
        "delta_s": delta_s,
        "final_score": final_score
    }

def eval_rg_mf(scenario: dict) -> dict:
    """
    [15] RG-MF (Furqan et al., 2026):
    Reliability-Gated Multimodal Fusion: M_g = r * M.
    Continuous linear scalar gating: r = sum(w_i * E_i) without discrete step gates
    and without cross-modal contradiction penalty (Phi_c).
    """
    S_base = scenario["S_base"]
    raw_delta = scenario["raw_delta"]
    # Linear unpenalized fusion
    r = (0.30 * scenario["Ec"] + 0.25 * scenario["Eh"] + 0.15 * scenario["Ee"] +
         0.15 * scenario["Eu"] + 0.15 * scenario["Ef"])
    delta_s = r * raw_delta
    final_score = S_base + delta_s
    return {
        "method": "RG-MF [15]",
        "adaptation_factor": round(r, 4),
        "delta_s": round(delta_s, 2),
        "final_score": round(final_score, 2)
    }

def eval_rel_cas(scenario: dict) -> dict:
    """
    REL-CAS (Proposed Framework):
    R = (0.30*Ec + 0.25*Eh + 0.15*Ee + 0.15*Eu + 0.15*Ef) * Phi_c
    A(R) in {1.0, 0.5, 0.2, 0.0}
    S_final = S_base + A(R) * Delta
    """
    S_base = scenario["S_base"]
    raw_delta = scenario["raw_delta"]
    
    evidence_dict = {
        "current_evidence": scenario["Ec"],
        "history_evidence": scenario["Eh"],
        "env_evidence": scenario["Ee"],
        "usage_evidence": scenario["Eu"],
        "feedback_evidence": scenario["Ef"],
    }
    is_contradictory = (scenario["Phi_c"] < 1.0)
    R, level = calculate_reliability_score(evidence_dict, is_contradictory)
    gate_state, A, reason = evaluate_reliability_gate(R, trend="STABLE", has_previous_rec=True)
    
    delta_s = A * raw_delta
    final_score = S_base + delta_s
    return {
        "method": "REL-CAS (Proposed)",
        "reliability_score": round(R, 4),
        "reliability_state": level,
        "adaptation_factor": A,
        "delta_s": round(delta_s, 2),
        "final_score": round(final_score, 2)
    }


def run_benchmark():
    print("Executing Common Benchmark across all 7 scenarios...")
    results = []
    
    methods = [
        ("Content-Based ML [2]", eval_content_based_ml),
        ("NCF [12]", eval_ncf),
        ("MAFAR [13]", eval_mafar),
        ("RG-MF [15]", eval_rg_mf),
        ("REL-CAS (Proposed)", eval_rel_cas)
    ]
    
    # Latency benchmarking (1,000 runs per method)
    latencies = {}
    for m_name, fn in methods:
        times = []
        for _ in range(1000):
            t0 = time.perf_counter()
            for sc in SCENARIOS:
                fn(sc)
            t1 = time.perf_counter()
            times.append((t1 - t0) * 1000.0 / len(SCENARIOS))
        latencies[m_name] = {
            "mean_ms": round(statistics.mean(times), 4),
            "median_ms": round(statistics.median(times), 4)
        }
    
    # Run evaluations
    for sc in SCENARIOS:
        sc_res = {
            "scenario_id": sc["id"],
            "scenario_name": sc["name"],
            "short_name": sc["short_name"],
            "Ec": sc["Ec"], "Eh": sc["Eh"], "Ee": sc["Ee"],
            "Eu": sc["Eu"], "Ef": sc["Ef"], "Phi_c": sc["Phi_c"],
            "S_base": sc["S_base"], "raw_delta": sc["raw_delta"]
        }
        for m_name, fn in methods:
            out = fn(sc)
            sc_res[f"{m_name}_delta_s"] = out["delta_s"]
            sc_res[f"{m_name}_final"] = out["final_score"]
            sc_res[f"{m_name}_factor"] = out["adaptation_factor"]
        results.append(sc_res)
    
    # Save CSV
    csv_path = "evaluation/benchmark_comparison_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print(f"Saved benchmark CSV to {csv_path}")

    # Save JSON with Latency
    json_path = "evaluation/benchmark_comparison_results.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"scenarios": results, "latencies": latencies}, f, indent=2)
    print(f"Saved benchmark JSON to {json_path}")
    
    # Generate Publication Comparison Bar Chart
    generate_bar_chart(results, latencies)


def generate_bar_chart(results, latencies):
    print("Rendering publication-quality comparison bar charts...")
    
    labels = [r["short_name"] for r in results]
    x = np.arange(len(labels))
    width = 0.16
    
    fig, ax = plt.subplots(figsize=(14, 6.5), dpi=300)
    
    # Methods & Color Palette (Clean IEEE Publication palette)
    method_data = [
        ("Content-Based ML [2]", "#64748B", [r["Content-Based ML [2]_delta_s"] for r in results]),
        ("NCF [12]", "#EF4444", [r["NCF [12]_delta_s"] for r in results]),
        ("MAFAR [13]", "#F59E0B", [r["MAFAR [13]_delta_s"] for r in results]),
        ("RG-MF [15]", "#3B82F6", [r["RG-MF [15]_delta_s"] for r in results]),
        ("REL-CAS (Proposed)", "#10B981", [r["REL-CAS (Proposed)_delta_s"] for r in results]),
    ]
    
    for i, (name, color, vals) in enumerate(method_data):
        offset = (i - 2) * width
        rects = ax.bar(x + offset, vals, width, label=name, color=color, edgecolor="black", linewidth=0.6, alpha=0.92)
        # Value labels above bars
        for rect in rects:
            height = rect.get_height()
            if height > 0:
                ax.annotate(f"{height:.1f}",
                            xy=(rect.get_x() + rect.get_width() / 2, height),
                            xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", fontsize=7.2, fontweight="bold",
                            color="#1E293B")
    
    ax.set_title("Comparative Analysis of Recommendation Score Modulation Across Controlled Scenarios\n(Common Benchmark on Base Score $S_{base}=60.0$)", 
                 fontsize=12, fontweight="bold", pad=15, color="#0F172A")
    ax.set_ylabel(r"Applied Adaptive Score Change ($\Delta S$)", fontsize=10, fontweight="bold", color="#1E293B")
    ax.set_xlabel("Controlled Research Scenarios", fontsize=10, fontweight="bold", labelpad=10, color="#1E293B")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.8, fontweight="semibold")
    ax.set_ylim(0, 50)
    
    ax.grid(axis="y", linestyle="--", alpha=0.4, color="#94A3B8")
    ax.set_axisbelow(True)
    
    # Legend placed horizontally at top-center with no overlap
    legend = ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.98), ncol=5,
                       frameon=True, framealpha=0.95, facecolor="#F8FAFC", 
                       edgecolor="#CBD5E1", fontsize=8.8)
    legend.get_frame().set_linewidth(0.8)
    
    # Annotations highlighting key scientific contributions
    ax.annotate(r"Contradiction Penalty" + "\n" + r"($\Phi_c=0.70 \Rightarrow A=0.50$)",
                xy=(4 + 2 * width, 20.0), xytext=(3.6, 29),
                arrowprops=dict(facecolor="#10B981", shrink=0.08, width=1.2, headwidth=5),
                fontsize=7.8, fontweight="bold", color="#065F46",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#ECFDF5", edgecolor="#10B981", lw=0.8))
                
    ax.annotate(r"Regimen Retention Gate" + "\n" + r"($R < 0.30 \Rightarrow A=0.00$)",
                xy=(5 + 2 * width, 0.0), xytext=(4.8, 12),
                arrowprops=dict(facecolor="#10B981", shrink=0.08, width=1.2, headwidth=5),
                fontsize=7.8, fontweight="bold", color="#065F46",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#ECFDF5", edgecolor="#10B981", lw=0.8))

    plt.tight_layout()
    png_path = "evaluation/benchmark_comparison_score_changes.png"
    svg_path = "evaluation/benchmark_comparison_score_changes.svg"
    plt.savefig(png_path, dpi=300)
    plt.savefig(svg_path, format="svg")
    plt.close()
    print(f"Saved bar charts to {png_path} and {svg_path}")

    # Copy to brain artifact directory
    brain_dir = r"C:\Users\dilee\.gemini\antigravity-ide\brain\bac657bc-3f62-4712-a059-8f0ee4bb7c18"
    if os.path.exists(brain_dir):
        import shutil
        shutil.copy2(png_path, os.path.join(brain_dir, "benchmark_comparison_score_changes.png"))
        print(f"Copied image to brain artifact directory.")

if __name__ == "__main__":
    run_benchmark()
