#!/usr/bin/env python3
"""Generate the unified comparison figure for the paper.

Shows exact action for all rule sources across three benchmarks:
unified (84), blind (40), and MuJoCo blind (30).
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import os

# ── Data ──────────────────────────────────────────────────────────────
benchmarks = ["Unified\n(84 cases)", "Blind\n(40 cases)", "MuJoCo blind\n(30 cases)"]

# gemma3:1b
gemma_data = {
    "Base model":       [25.0, 37.5, 13.3],
    "Discovered (R6+R7)":[36.9, None, None],
    "Random (50 seeds)": [38.7, None, None],
    "Original compiler": [32.1, 40.0, None],
    "Human baseline":   [61.9, 55.0, 46.7],
}

# Colors
colors = {
    "Base model":       "#d62728",
    "Discovered (R6+R7)":"#ff7f0e",
    "Random (50 seeds)": "#bcbd22",
    "Original compiler": "#2ca02c",
    "Human baseline":   "#1f77b4",
}

# ── Plot ──────────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5.5))

x = np.arange(len(benchmarks))
width = 0.15
n_sources = len(gemma_data)

for i, (source, values) in enumerate(gemma_data.items()):
    offset = (i - (n_sources - 1) / 2) * width
    # Filter out None values
    plot_vals = []
    plot_x = []
    for j, v in enumerate(values):
        if v is not None:
            plot_vals.append(v)
            plot_x.append(x[j] + offset)
    
    bars = ax.bar(plot_x, plot_vals, width, label=source, color=colors[source],
                  edgecolor="white", linewidth=0.5)
    
    # Add value labels
    for bar, val in zip(bars, plot_vals):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.8,
                f"{val:.1f}%", ha="center", va="bottom", fontsize=8, fontweight="bold")

ax.set_ylabel("Exact Action (%)", fontsize=12)
ax.set_xticks(x)
ax.set_xticklabels(benchmarks, fontsize=10)
ax.set_ylim(0, 85)
ax.legend(loc="upper left", fontsize=9, framealpha=0.9)
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_title("gemma3:1b — Compiled Safety Memory Across Benchmarks", fontsize=13, fontweight="bold")

# Add annotation
ax.annotate("Human rules beat base\nby 13–37 points\nacross all benchmarks",
            xy=(1.0, 55.0), xytext=(2.3, 70),
            arrowprops=dict(arrowstyle="->", color="gray", lw=1.2),
            fontsize=9, color="#333333", ha="center")

plt.tight_layout()
out = os.path.join(os.path.dirname(__file__), "..", "..", "figures",
                   "unified_comparison_all_benchmarks.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
plt.savefig(out, dpi=150, bbox_inches="tight")
print(f"Saved → {out}")
