"""
Generates IEEE Publication-Quality Research Figures:
- Figure 1: System Architecture of the Reliability-Gated Longitudinal Skincare Recommendation Framework
- Figure 2: Reliability-Gated Longitudinal Recommendation Workflow

Exports:
- evaluation/figure1_system_architecture.png (>= 300 DPI)
- evaluation/figure1_system_architecture.svg
- evaluation/figure2_reliability_gated_workflow.png (>= 300 DPI)
- evaluation/figure2_reliability_gated_workflow.svg

DOES NOT MODIFY ANY PRODUCTION APPLICATION CODE.
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, ArrowStyle, PathPatch
import matplotlib.patheffects as pe

OUT_DIR = "evaluation"
os.makedirs(OUT_DIR, exist_ok=True)

# Common styling constants for IEEE publication
FONT_FAMILY = "sans-serif"
COLOR_BG = "#ffffff"
COLOR_TEXT = "#0f172a"
COLOR_MUTED = "#475569"
COLOR_BORDER = "#94a3b8"
COLOR_PRIMARY = "#1e3a8a"       # Deep navy blue
COLOR_ACCENT = "#0284c7"        # Cerulean
COLOR_SUCCESS = "#059669"       # Emerald
COLOR_WARNING = "#d97706"       # Amber
COLOR_DANGER = "#dc2626"        # Ruby red
COLOR_PURPLE = "#7c3aed"        # Purple
COLOR_BOX_BG = "#f8fafc"        # Light slate
COLOR_BOX_HIGHLIGHT = "#f0fdf4" # Very light green/blue


def draw_box(ax, x, y, w, h, title, subtitle="", box_bg="#f8fafc", border_color="#64748b", title_color="#0f172a", title_size=9, sub_size=7.5, title_weight="bold", rad=0.03):
    """Draws a rounded card with a title and multi-line subtitle."""
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad={rad},rounding_size={rad}",
        facecolor=box_bg,
        edgecolor=border_color,
        linewidth=1.2,
        zorder=3
    )
    ax.add_patch(box)
    
    # Title
    if subtitle:
        title_y = y + h * 0.68
        sub_y = y + h * 0.32
        ax.text(x + w / 2, title_y, title, ha="center", va="center", fontsize=title_size, fontweight=title_weight, color=title_color, zorder=4)
        ax.text(x + w / 2, sub_y, subtitle, ha="center", va="center", fontsize=sub_size, color=COLOR_MUTED, zorder=4)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=title_size, fontweight=title_weight, color=title_color, zorder=4)
    return box


def draw_arrow(ax, x1, y1, x2, y2, label="", color="#475569", lw=1.2, ls="-", label_offset=(0, 0), label_size=7, label_color="#334155"):
    """Draws a directional connector with optional centered label."""
    ax.annotate(
        "",
        xy=(x2, y2), xycoords="data",
        xytext=(x1, y1), textcoords="data",
        arrowprops=dict(
            arrowstyle="-|>",
            color=color,
            lw=lw,
            ls=ls,
            mutation_scale=11,
            shrinkA=2, shrinkB=2
        ),
        zorder=2
    )
    if label:
        mid_x = (x1 + x2) / 2 + label_offset[0]
        mid_y = (y1 + y2) / 2 + label_offset[1]
        ax.text(
            mid_x, mid_y, label,
            ha="center", va="center",
            fontsize=label_size,
            fontweight="medium",
            color=label_color,
            bbox=dict(boxstyle="square,pad=0.15", facecolor="#ffffff", edgecolor="none", alpha=0.9),
            zorder=5
        )


# ==============================================================================
# FIGURE 1: SYSTEM ARCHITECTURE
# ==============================================================================
def generate_figure1():
    fig, ax = plt.subplots(figsize=(13.0, 7.8), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#ffffff")

    # Title Banner
    ax.text(
        50, 97.5,
        "System Architecture of the Reliability-Gated Longitudinal Skincare Recommendation Framework",
        ha="center", va="top",
        fontsize=12.5, fontweight="bold", color="#0f172a"
    )
    ax.text(
        50, 95.0,
        "End-to-End Multi-Modal Evidence Fusion, Gating Pipeline, Formulation Modulation & Longitudinal Storage",
        ha="center", va="top",
        fontsize=8.5, color="#64748b"
    )

    # -------------------------------------------------------------
    # TIER 1: CLIENT & INTERFACE LAYER (Left Column)
    # -------------------------------------------------------------
    draw_box(ax, 2, 85, 20, 6.5, "Client Interface Layer", "Vanilla HTML5 / CSS3 / JavaScript (SPA)", box_bg="#f1f5f9", border_color="#94a3b8", title_color="#1e293b", title_size=9)
    draw_box(ax, 2, 70, 20, 12, "User & Profile Context", "Demographics • Budget • Climate\nPrimary Concerns • Skin Type\n(User, UserProfile, SkinProfile)", box_bg="#ffffff", border_color="#cbd5e1", title_color="#0f172a", title_size=8.5, sub_size=7)
    draw_box(ax, 2, 53, 20, 14, "Facial Image Assessment", "Computer Vision Quality Check\nRegion Localization & Metrics\n(SkinAnalysis, SkinFeature)", box_bg="#ffffff", border_color="#cbd5e1", title_color="#0f172a", title_size=8.5, sub_size=7)
    draw_box(ax, 2, 36, 20, 14, "Product & Safety Catalog", "Active Product Knowledge Base\nINCI Ingredient Restrictions\nComedogenic / Irritancy Filters", box_bg="#ffffff", border_color="#cbd5e1", title_color="#0f172a", title_size=8.5, sub_size=7)
    draw_box(ax, 2, 19, 20, 14, "Telemetry & Tracking", "Real-Time Weather & AQI Telemetry\nAdherence Logs (UsageLog)\nTolerability Reports (Feedback)", box_bg="#ffffff", border_color="#cbd5e1", title_color="#0f172a", title_size=8.5, sub_size=7)

    # -------------------------------------------------------------
    # TIER 2: MULTI-MODAL EVIDENCE NORMALIZATION (Middle-Left)
    # -------------------------------------------------------------
    draw_box(ax, 26, 85, 23, 6.5, "Multi-Channel Evidence Fusion", "Normalized Channel Coefficients E_i in [0.0, 1.0]", box_bg="#e0f2fe", border_color="#38bdf8", title_color="#0369a1", title_size=9)

    evidence_boxes = [
        ("Current Evidence (E_c)", "Weight: 0.30 • CV quality & confidence", 74),
        ("Historical Evidence (E_h)", "Weight: 0.25 • Longitudinal scan depth", 62),
        ("Environmental Evidence (E_e)", "Weight: 0.15 • Real UV, temp, humidity, AQI", 50),
        ("Usage Adherence (E_u)", "Weight: 0.15 • 30-day regimen log count", 38),
        ("Feedback Evidence (E_f)", "Weight: 0.15 • User ratings & tolerance", 26),
    ]
    for title, desc, y_pos in evidence_boxes:
        draw_box(ax, 26, y_pos, 23, 9.5, title, desc, box_bg="#ffffff", border_color="#93c5fd", title_color="#1e40af", title_size=8, sub_size=6.8)

    # Invariance & Contradiction Box
    draw_box(ax, 26, 12, 23, 11, "Consistency Check (Phi_c)", "Cross-Channel Contradiction Detection\nPhi_c = 1.00 (Consistent Evidence)\nPhi_c = 0.70 (Material Discrepancy)", box_bg="#fffbeb", border_color="#f59e0b", title_color="#b45309", title_size=8, sub_size=6.8)

    # Connectors from Tier 1 to Tier 2
    draw_arrow(ax, 22, 60, 26, 78, color="#0284c7")
    draw_arrow(ax, 22, 60, 26, 66, color="#0284c7")
    draw_arrow(ax, 22, 26, 26, 54, color="#0284c7")
    draw_arrow(ax, 22, 26, 26, 42, color="#0284c7")
    draw_arrow(ax, 22, 26, 26, 30, color="#0284c7")
    draw_arrow(ax, 37.5, 26, 37.5, 23, color="#b45309")

    # -------------------------------------------------------------
    # TIER 3: RELIABILITY ENGINE & STEP GATE (Middle-Right)
    # -------------------------------------------------------------
    draw_box(ax, 53, 85, 20, 6.5, "Reliability & Gating Core", "R = (sum w_i * E_i) * Phi_c", box_bg="#ede9fe", border_color="#a855f7", title_color="#6b21a8", title_size=9)
    draw_box(ax, 53, 67, 20, 15, "Reliability Assessment", "Linear Evidence Combination\nPenalty Dampening via Phi_c\nNormalized Score R in [0.0, 1.0]", box_bg="#ffffff", border_color="#c084fc", title_color="#581c87", title_size=8.5, sub_size=7)
    
    # Reliability Gate (Diamond-like logic card)
    draw_box(ax, 53, 44, 20, 19, "Reliability Gate", "Threshold-Gated Multi-State Selection\n• HIGH (>=0.75) -> A = 1.00\n• MEDIUM (>=0.50) -> A = 0.50\n• LOW (>=0.30) -> A = 0.20\n• INSUFFICIENT (<0.30) -> A = 0.00", box_bg="#fdf4ff", border_color="#d946ef", title_color="#86198f", title_size=9, sub_size=6.8, title_weight="bold")

    # Connectors from Evidence & Inconsistency to Reliability
    draw_arrow(ax, 49, 78, 53, 75, color="#7c3aed")
    draw_arrow(ax, 49, 66, 53, 75, color="#7c3aed")
    draw_arrow(ax, 49, 54, 53, 75, color="#7c3aed")
    draw_arrow(ax, 49, 42, 53, 75, color="#7c3aed")
    draw_arrow(ax, 49, 30, 53, 75, color="#7c3aed")
    draw_arrow(ax, 49, 18, 63, 67, label="Penalty (x 0.70)", color="#b45309", label_offset=(0, 0))

    draw_arrow(ax, 63, 67, 63, 63, color="#7c3aed")

    # -------------------------------------------------------------
    # TIER 4: RECOMMENDATION & FORMULATION ENGINE (Right Column)
    # -------------------------------------------------------------
    draw_box(ax, 77, 85, 21, 6.5, "Recommendation Generation", "Dynamic Formulation Modulation", box_bg="#dcfce7", border_color="#22c55e", title_color="#15803d", title_size=9)
    draw_box(ax, 77, 69, 21, 13, "Base Recommendation", "Baseline Scoring S_base(p)\nSkin Type Match • Concern Fit\nIngredient Safety • Budget Profile", box_bg="#ffffff", border_color="#86efac", title_color="#14532d", title_size=8.5, sub_size=7)

    # Branch: Update/Adapt vs Retain Previous
    draw_box(ax, 77, 49, 21, 16, "Dynamic Formulation Modulation", "S_final(p) = S_base(p) + A(R) * Delta(p)\nDelta(p) = Context Modifiers\n(Trend Soothing & Ambient UV/Humidity)", box_bg="#f0fdf4", border_color="#16a34a", title_color="#15803d", title_size=8.5, sub_size=7)
    draw_box(ax, 53, 20, 20, 18, "Retain Previous Regimen", "Preserve Verified Prior Regimen\nZero Score Drift (Delta = 0.0)\nBypasses Formulation Churn", box_bg="#fff1f2", border_color="#f43f5e", title_color="#9f1239", title_size=8.5, sub_size=7)

    # Connectors from Gate to Branches
    draw_arrow(ax, 73, 53, 77, 57, label="Adapt (A > 0.0)", color="#16a34a", label_offset=(-2, 3))
    draw_arrow(ax, 63, 44, 63, 38, label="Retain (R < 0.30)", color="#e11d48", label_offset=(4, 0))

    # Connectors from Base Rec to Modulator
    draw_arrow(ax, 87.5, 69, 87.5, 65, color="#16a34a")

    # -------------------------------------------------------------
    # TIER 5: FINAL REGIMEN & LONGITUDINAL FEEDBACK (Bottom Flow)
    # -------------------------------------------------------------
    draw_box(ax, 77, 23, 21, 22, "Final Regimen Assembler", "AM Routine (Cleanser, Serum, SPF)\nPM Routine (Cleanser, Serum, Cream)\nDTO Serialization & Diagnostics\n(RecommendationResponseDto)", box_bg="#ffffff", border_color="#0284c7", title_color="#0369a1", title_size=8.5, sub_size=7)

    draw_arrow(ax, 87.5, 49, 87.5, 45, color="#16a34a")
    draw_arrow(ax, 73, 29, 77, 29, color="#e11d48")

    draw_box(ax, 77, 5, 21, 14, "Longitudinal Persistence", "Active Regimen Supersession\nRecommendation & Items Table\nAudit Trail & Explainability Meta", box_bg="#f8fafc", border_color="#64748b", title_color="#334155", title_size=8.5, sub_size=6.8)

    draw_arrow(ax, 87.5, 23, 87.5, 19, color="#0284c7")

    # Feedback Loop arrow back to Left tracking
    ax.annotate(
        "",
        xy=(12, 19), xycoords="data",
        xytext=(77, 10), textcoords="data",
        arrowprops=dict(
            arrowstyle="-|>",
            color="#475569",
            lw=1.3,
            ls="--",
            connectionstyle="arc3,rad=-0.12",
            mutation_scale=11
        ),
        zorder=2
    )
    ax.text(
        45, 4.5,
        "Closed-Loop Feedback: Product Usage Logging & Adverse Event Reporting (Next Recommendation Cycle)",
        ha="center", va="center",
        fontsize=7.8, fontweight="bold", color="#475569",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="#ffffff", edgecolor="#cbd5e1", alpha=0.95),
        zorder=5
    )

    plt.tight_layout()
    png_path = os.path.join(OUT_DIR, "figure1_system_architecture.png")
    svg_path = os.path.join(OUT_DIR, "figure1_system_architecture.svg")
    plt.savefig(png_path, dpi=300, facecolor="#ffffff")
    plt.savefig(svg_path, format="svg", facecolor="#ffffff")
    plt.close()
    print(f"[OK] Figure 1 saved to: {png_path} and {svg_path}")


# ==============================================================================
# FIGURE 2: RELIABILITY-GATED WORKFLOW
# ==============================================================================
def generate_figure2():
    fig, ax = plt.subplots(figsize=(10.5, 12.8), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#ffffff")

    # Title Banner
    ax.text(
        50, 98.2,
        "Reliability-Gated Longitudinal Recommendation Workflow",
        ha="center", va="top",
        fontsize=13.0, fontweight="bold", color="#0f172a"
    )
    ax.text(
        50, 96.2,
        "Sequential Execution Flow: Evidence Normalization, Invariance Check, Step Gating & Controlled Regimen Modulation",
        ha="center", va="top",
        fontsize=8.5, color="#64748b"
    )

    box_w = 46
    box_x = 27

    # Step 1: Request
    draw_box(ax, box_x, 90.0, box_w, 4.5, "1. API Trigger", "POST /api/recommendations/adaptive (Authenticated User Session)", box_bg="#f1f5f9", border_color="#94a3b8", title_size=9, sub_size=7.5)
    draw_arrow(ax, 50, 90.0, 50, 87.2)

    # Step 2: Evidence Collection
    draw_box(ax, box_x, 82.5, box_w, 4.7, "2. Multi-Channel Evidence Extraction", "Query Active Database Records across 5 Disparate Channels\n(Current CV Scan, Trajectory Delta, Ambient Context, Usage Logs, Feedback)", box_bg="#ffffff", border_color="#93c5fd", title_color="#1e40af", title_size=8.5, sub_size=6.8)
    draw_arrow(ax, 50, 82.5, 50, 79.7)

    # Step 3: Evidence Normalization
    draw_box(ax, box_x, 75.0, box_w, 4.7, "3. Channel Normalization", "Compute Normalized Scores E_c, E_h, E_e, E_u, E_f in [0.0, 1.0]\nDiscrete Quantization for Scan Count, Telemetry Availability & Review Volume", box_bg="#ffffff", border_color="#93c5fd", title_color="#1e40af", title_size=8.5, sub_size=6.8)
    draw_arrow(ax, 50, 75.0, 50, 72.2)

    # Step 4: Consistency & Invariance Check
    draw_box(ax, box_x, 66.5, box_w, 5.7, "4. Evidence Invariance & Contradiction Check", "Cross-Validate Objective CV Trajectory vs. Subjective Feedback Reports\n• If Conflict Detected (e.g. CV Improved but Breakout Reported) -> Phi_c = 0.70\n• If Evidence Mutually Consistent -> Phi_c = 1.00", box_bg="#fffbeb", border_color="#f59e0b", title_color="#b45309", title_size=8.5, sub_size=6.8)
    draw_arrow(ax, 50, 66.5, 50, 63.7)

    # Step 5: Reliability Calculation
    draw_box(ax, box_x, 59.0, box_w, 4.7, "5. Reliability Score Computation", "R = (0.30*E_c + 0.25*E_h + 0.15*E_e + 0.15*E_u + 0.15*E_f) * Phi_c\nBounded Continuous Metric: R in [0.0, 1.0]", box_bg="#ede9fe", border_color="#a855f7", title_color="#6b21a8", title_size=8.5, sub_size=6.8)
    draw_arrow(ax, 50, 59.0, 50, 56.2)

    # Step 6: Four Gated States (Detailed horizontal breakdown)
    draw_box(ax, 10, 48.0, 80, 8.2, "6. Multi-State Reliability Gate Evaluation", "Explicit Step-Function Mapping: Thresholds Partition Reliability into 4 Operational Regimes", box_bg="#fdf4ff", border_color="#d946ef", title_color="#86198f", title_size=9, sub_size=7.5)

    # Sub-state cards inside Step 6
    sub_w = 18.5
    draw_box(ax, 11, 40.5, sub_w, 6.8, "HIGH (R >= 0.75)", "A = 1.00\nFull Adaptation Permitted", box_bg="#f0fdf4", border_color="#22c55e", title_color="#15803d", title_size=8, sub_size=6.8)
    draw_box(ax, 31, 40.5, sub_w, 6.8, "MEDIUM (0.50 <= R < 0.75)", "A = 0.50\nBounded Half-Weight Update", box_bg="#eff6ff", border_color="#3b82f6", title_color="#1d4ed8", title_size=7.8, sub_size=6.8)
    draw_box(ax, 51, 40.5, sub_w, 6.8, "LOW (0.30 <= R < 0.50)", "A = 0.20\nConservative Baseline Bias", box_bg="#fffbeb", border_color="#f59e0b", title_color="#b45309", title_size=8, sub_size=6.8)
    draw_box(ax, 71, 40.5, sub_w, 6.8, "INSUFFICIENT (R < 0.30)", "A = 0.00\nZero Adaptation / Retain", box_bg="#fff1f2", border_color="#ef4444", title_color="#b91c1c", title_size=7.8, sub_size=6.8)

    # Connectors from Gate box to sub-cards
    draw_arrow(ax, 20.25, 48.0, 20.25, 47.3, color="#d946ef")
    draw_arrow(ax, 40.25, 48.0, 40.25, 47.3, color="#d946ef")
    draw_arrow(ax, 60.25, 48.0, 60.25, 47.3, color="#d946ef")
    draw_arrow(ax, 80.25, 48.0, 80.25, 47.3, color="#d946ef")

    # Step 7: Dual-Path Branching Decision
    # Left Branch: Dynamic Adaptation (A > 0.0)
    draw_box(ax, 11, 29.5, 48, 8.5, "7A. Dynamic Formulation Modulation (A > 0.0)", "1. Compute un-gated Base Score: S_base(p) from skin type, concerns & budget\n2. Compute un-gated Dynamic Delta: Delta(p) from trend & ambient context\n3. Modulate: S_final(p) = S_base(p) + A(R) * Delta(p)", box_bg="#f0fdf4", border_color="#16a34a", title_color="#15803d", title_size=8.5, sub_size=6.8)

    # Right Branch: Retain Previous Regimen (A = 0.0)
    draw_box(ax, 63, 29.5, 27, 8.5, "7B. Regimen Retention (A = 0.0)", "If Prior Recommendation Exists:\nPreserve Previous Regimen (Delta = 0.0)\nElse: Fallback Gentle Essentials", box_bg="#fff1f2", border_color="#f43f5e", title_color="#9f1239", title_size=8.5, sub_size=6.8)

    # Branching arrows
    draw_arrow(ax, 35, 40.5, 35, 38.0, label="Adaptation Factor A in {1.0, 0.5, 0.2}", color="#16a34a", label_offset=(0, 0))
    draw_arrow(ax, 80.25, 40.5, 76.5, 38.0, label="A = 0.00", color="#dc2626", label_offset=(0, 0))

    # Step 8: Rejoin into Routine Assembly & Serialization
    draw_box(ax, box_x, 21.0, box_w, 5.5, "8. Routine Assembly & Step Categorization", "Partition Ranked Products into AM (Sunscreen) & PM (Nourishing) Regimens\nPopulate Explainable Metadata: {baseScore, deltaScore, matchScore, Factor A}", box_bg="#ffffff", border_color="#0284c7", title_color="#0369a1", title_size=8.5, sub_size=6.8)

    draw_arrow(ax, 35, 29.5, 42, 26.5, color="#16a34a")
    draw_arrow(ax, 76.5, 29.5, 58, 26.5, color="#dc2626")

    # Step 9: Database Persistence
    draw_box(ax, box_x, 13.5, box_w, 4.7, "9. Relational Database Persistence", "Supersede Prior Active Recommendation -> Insert New ACTIVE Recommendation Record\nPersist Individual RecommendationItem Rows with Math Rationale Audit Payload", box_bg="#ffffff", border_color="#64748b", title_color="#334155", title_size=8.5, sub_size=6.8)
    draw_arrow(ax, 50, 21.0, 50, 18.2)

    # Step 10: Feedback & Next Cycle
    draw_box(ax, box_x, 6.0, box_w, 4.7, "10. User Delivery & Longitudinal Feedback Loop", "Frontend Diagnostic Display: 5-Bar Breakdown, State Badge, Factor A Badge\nSubsequent Usage Logs & Tolerance Reviews Feed Next Longitudinal Assessment", box_bg="#f8fafc", border_color="#475569", title_color="#0f172a", title_size=8.5, sub_size=6.8)
    draw_arrow(ax, 50, 13.5, 50, 10.7)

    # Feedback loop indicator
    ax.annotate(
        "",
        xy=(box_x, 84.8), xycoords="data",
        xytext=(box_x, 8.3), textcoords="data",
        arrowprops=dict(
            arrowstyle="-|>",
            color="#64748b",
            lw=1.2,
            ls=":",
            connectionstyle="arc3,rad=-0.25",
            mutation_scale=10
        ),
        zorder=2
    )
    ax.text(
        13.5, 48.0,
        "Longitudinal Feedback Loop (Adherence & Tolerance Telemetry for Subsequent Regimen Adjustments)",
        ha="center", va="center",
        rotation=90,
        fontsize=7.2, fontweight="bold", color="#64748b",
        bbox=dict(boxstyle="square,pad=0.2", facecolor="#ffffff", edgecolor="#cbd5e1", alpha=0.9),
        zorder=5
    )

    plt.tight_layout()
    png_path = os.path.join(OUT_DIR, "figure2_reliability_gated_workflow.png")
    svg_path = os.path.join(OUT_DIR, "figure2_reliability_gated_workflow.svg")
    plt.savefig(png_path, dpi=300, facecolor="#ffffff")
    plt.savefig(svg_path, format="svg", facecolor="#ffffff")
    plt.close()
    print(f"[OK] Figure 2 saved to: {png_path} and {svg_path}")


if __name__ == "__main__":
    generate_figure1()
    generate_figure2()
