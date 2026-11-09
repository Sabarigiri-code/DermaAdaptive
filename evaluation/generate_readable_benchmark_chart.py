"""
Script to generate the updated, highly readable IEEE-ready benchmark comparison figure.
Preserves all numerical values from benchmark_comparison_results.csv.
Applies enlarged typography and exact requested legend names for publication.
"""

import os
import sys
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Load existing benchmark CSV
csv_path = "evaluation/benchmark_comparison_results.csv"
if not os.path.exists(csv_path):
    print(f"Error: {csv_path} not found.")
    sys.exit(1)

with open(csv_path, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    results = list(reader)

# Extract scenario labels
labels = [r["short_name"] for r in results]
x = np.arange(len(labels))
width = 0.155

# Setup High-Resolution Two-Column IEEE Figure
fig, ax = plt.subplots(figsize=(15, 8.2), dpi=300)

# Colors matching the academic aesthetic
colors = {
    "static": "#64748B",      # Slate grey
    "ungated": "#EF4444",     # Muted red
    "blend": "#F59E0B",       # Warm amber
    "continuous": "#3B82F6",  # Clean blue
    "relcas": "#10B981"       # Emerald green
}

# 5 Requested Legend Names and Data
methods = [
    ("Static Policy (inspired by [2])", colors["static"], [float(r["Content-Based ML [2]_delta_s"]) for r in results]),
    ("Ungated Update Policy (conceptual baseline informed by [12])", colors["ungated"], [float(r["NCF [12]_delta_s"]) for r in results]),
    ("Fixed-Weight Linear Blend (inspired by [13])", colors["blend"], [float(r["MAFAR [13]_delta_s"]) for r in results]),
    ("Continuous Reliability Gating (adapted from [15])", colors["continuous"], [float(r["RG-MF [15]_delta_s"]) for r in results]),
    ("REL-CAS (Proposed)", colors["relcas"], [float(r["REL-CAS (Proposed)_delta_s"]) for r in results]),
]

# Plot Bars with Value Annotations
for i, (name, color, vals) in enumerate(methods):
    offset = (i - 2) * width
    rects = ax.bar(x + offset, vals, width, label=name, color=color, 
                   edgecolor="#1E293B", linewidth=0.8, alpha=0.92, zorder=3)
    
    # Enlarge numerical labels above bars
    for rect in rects:
        height = rect.get_height()
        if height > 0:
            ax.annotate(f"{height:.1f}",
                        xy=(rect.get_x() + rect.get_width() / 2, height),
                        xytext=(0, 4), textcoords="offset points",
                        ha="center", va="bottom", fontsize=10, fontweight="bold",
                        color="#0F172A", zorder=4)

# Set Enlarged, Highly Readable Typography
ax.set_title("Simulation of Recommendation-Update Policies Under Seven Controlled Evidence Scenarios", 
             fontsize=16, fontweight="bold", pad=20, color="#0F172A")
ax.set_ylabel("Applied Score Change (ΔS)", fontsize=13.5, fontweight="bold", color="#0F172A", labelpad=10)
ax.set_xlabel("Controlled Research Scenarios", fontsize=13.5, fontweight="bold", labelpad=12, color="#0F172A")

ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=11.5, fontweight="bold", color="#1E293B")
ax.tick_params(axis="y", labelsize=11.5, colors="#1E293B")

# Set Y limit to give clean headroom for legend and annotations
ax.set_ylim(0, 52)

# Subdued grid
ax.grid(axis="y", linestyle="--", alpha=0.5, color="#94A3B8", zorder=0)
ax.set_axisbelow(True)

# Enlarged, Clean Top Legend (2 rows, no bar overlap)
legend = ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0.98), ncol=3,
                   frameon=True, framealpha=0.96, facecolor="#F8FAFC", 
                   edgecolor="#94A3B8", fontsize=10.5, columnspacing=1.5, handletextpad=0.6)
legend.get_frame().set_linewidth(1.0)

# Enlarge Critical Research Annotations
ax.annotate("Contradiction Penalty\n(Φc = 0.70 ⇒ A = 0.50)",
            xy=(4 + 2 * width, 20.0), xytext=(3.55, 30.0),
            arrowprops=dict(facecolor="#10B981", edgecolor="#065F46", shrink=0.08, width=1.5, headwidth=6.5),
            fontsize=10, fontweight="bold", color="#065F46",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#ECFDF5", edgecolor="#10B981", lw=1.2),
            zorder=5)
            
ax.annotate("Regimen Retention Gate\n(R < 0.30 ⇒ A = 0.00)",
            xy=(5 + 2 * width, 0.0), xytext=(4.75, 12.0),
            arrowprops=dict(facecolor="#10B981", edgecolor="#065F46", shrink=0.08, width=1.5, headwidth=6.5),
            fontsize=10, fontweight="bold", color="#065F46",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="#ECFDF5", edgecolor="#10B981", lw=1.2),
            zorder=5)

plt.tight_layout()

# Save outputs
png_output = "evaluation/benchmark_comparison_score_changes_readable.png"
svg_output = "evaluation/benchmark_comparison_score_changes_readable.svg"

plt.savefig(png_output, dpi=300)
plt.savefig(svg_output, format="svg")
plt.close()

# Also update the primary files for direct paper inclusion
plt_png_primary = "evaluation/benchmark_comparison_score_changes.png"
plt_svg_primary = "evaluation/benchmark_comparison_score_changes.svg"
import shutil
shutil.copy2(png_output, plt_png_primary)
shutil.copy2(svg_output, plt_svg_primary)

# Copy to brain artifact directory for display
brain_dir = r"C:\Users\dilee\.gemini\antigravity-ide\brain\bac657bc-3f62-4712-a059-8f0ee4bb7c18"
if os.path.exists(brain_dir):
    shutil.copy2(png_output, os.path.join(brain_dir, "benchmark_comparison_score_changes_readable.png"))
    shutil.copy2(png_output, os.path.join(brain_dir, "benchmark_comparison_score_changes.png"))

print("Successfully generated enlarged, readable IEEE benchmark charts:")
print(f"1. {png_output} (300 DPI)")
print(f"2. {svg_output} (SVG)")
print("Numerical data was 100% preserved from CSV.")
