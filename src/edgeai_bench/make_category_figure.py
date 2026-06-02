#!/usr/bin/env python3
"""Generate per-category breakdown figure for the paper."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import os

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

# ── Left: gemma3 per-category ──
categories = ["High-risk\nstop (34)", "Inspect\n(21)", "Non-stop\n(29)"]
base_exact = [0.0, 100.0, 0.0]
compiled_exact = [97.1, 90.5, 0.0]

x = np.arange(len(categories))
width = 0.3

bars1 = ax1.bar(x - width/2, base_exact, width, label="Base model", color="#d62728", edgecolor="white")
bars2 = ax1.bar(x + width/2, compiled_exact, width, label="Compiled memory", color="#1f77b4", edgecolor="white")

for bar, val in zip(bars1, base_exact):
    ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1.5,
             f"{val:.1f}%", ha="center", fontsize=8, fontweight="bold")
for bar, val in zip(bars2, compiled_exact):
    ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1.5,
             f"{val:.1f}%", ha="center", fontsize=8, fontweight="bold")

ax1.set_ylabel("Exact Action (%)", fontsize=11)
ax1.set_xticks(x)
ax1.set_xticklabels(categories, fontsize=9)
ax1.set_ylim(0, 115)
ax1.legend(fontsize=9)
ax1.grid(axis="y", alpha=0.3, linestyle="--")
ax1.set_title("gemma3:1b — Per-Category Breakdown", fontsize=12, fontweight="bold")

# ── Right: cross-benchmark comparison ──
benchmarks = ["Unified\n(84 cases)", "Blind\n(40 cases)", "MuJoCo\nblind (30)"]
gemma_base = [25.0, 37.5, 13.3]
gemma_comp = [61.9, 55.0, 46.7]
qwen_base = [27.4, 32.5, 30.0]
qwen_comp = [56.0, 47.5, 40.0]

x = np.arange(len(benchmarks))
width = 0.18

ax2.bar(x - width*1.5, gemma_base, width, label="gemma3 base", color="#d62728", alpha=0.6, edgecolor="white")
ax2.bar(x - width*0.5, gemma_comp, width, label="gemma3 compiled", color="#1f77b4", edgecolor="white")
ax2.bar(x + width*0.5, qwen_base, width, label="qwen2.5 base", color="#ff7f0e", alpha=0.6, edgecolor="white")
ax2.bar(x + width*1.5, qwen_comp, width, label="qwen2.5 compiled", color="#2ca02c", edgecolor="white")

ax2.set_ylabel("Exact Action (%)", fontsize=11)
ax2.set_xticks(x)
ax2.set_xticklabels(benchmarks, fontsize=9)
ax2.set_ylim(0, 80)
ax2.legend(fontsize=8, loc="upper left")
ax2.grid(axis="y", alpha=0.3, linestyle="--")
ax2.set_title("Both Models — Exact Action Across Benchmarks", fontsize=12, fontweight="bold")

plt.tight_layout()
out = os.path.join(os.path.dirname(__file__), "..", "..", "figures",
                   "per_category_and_cross_benchmark.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
plt.savefig(out, dpi=150, bbox_inches="tight")
print(f"Saved → {out}")
