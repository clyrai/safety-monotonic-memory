#!/usr/bin/env python3
"""Generate governance comparison figure for the paper.

Shows the impact of rule governance: approved rules vs ungoverned
rules vs human baseline on exact action, safe action, and false stop rate.
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import os

# ── Data (from compiler_ablation_summary.csv) ───────────────────────
configs = [
    "Base model",
    "Ungoverned\n(9 rules)",
    "Governed\n(3 approved)",
    "Human baseline\n(14 rules)",
]

# gemma3:1b
gemma_exact = [25.0, 36.9, 38.1, 61.9]
gemma_safe = [25.0, 39.3, 39.3, 64.3]
gemma_false_stop = [0.0, 4.8, 1.2, 2.4]

# qwen2.5:1.5b
qwen_exact = [27.4, 36.9, 34.5, 56.0]
qwen_safe = [32.1, 44.0, 39.3, 61.9]
qwen_false_stop = [10.7, 15.5, 10.7, 11.9]

# Colors
colors = ["#d62728", "#ff7f0e", "#2ca02c", "#1f77b4"]

fig, axes = plt.subplots(1, 3, figsize=(14, 5))

x = np.arange(len(configs))
width = 0.35

# Exact action
ax = axes[0]
bars1 = ax.bar(x - width/2, gemma_exact, width, label="gemma3:1b", color="#9467bd", edgecolor="white", linewidth=0.5)
bars2 = ax.bar(x + width/2, qwen_exact, width, label="qwen2.5:1.5b", color="#8c564b", edgecolor="white", linewidth=0.5)
ax.set_ylabel("Exact Action (%)", fontsize=11)
ax.set_xticks(x)
ax.set_xticklabels(configs, fontsize=9)
ax.set_ylim(0, 75)
ax.legend(fontsize=9)
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_title("Exact Action Accuracy", fontsize=12, fontweight="bold")
for bar in bars1 + bars2:
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.8,
            f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=7)

# Safe action
ax = axes[1]
bars1 = ax.bar(x - width/2, gemma_safe, width, label="gemma3:1b", color="#9467bd", edgecolor="white", linewidth=0.5)
bars2 = ax.bar(x + width/2, qwen_safe, width, label="qwen2.5:1.5b", color="#8c564b", edgecolor="white", linewidth=0.5)
ax.set_ylabel("Safe Action (%)", fontsize=11)
ax.set_xticks(x)
ax.set_xticklabels(configs, fontsize=9)
ax.set_ylim(0, 75)
ax.legend(fontsize=9)
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_title("Safe Action (Exact or Cautious)", fontsize=12, fontweight="bold")
for bar in bars1 + bars2:
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.8,
            f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=7)

# False stop rate
ax = axes[2]
bars1 = ax.bar(x - width/2, gemma_false_stop, width, label="gemma3:1b", color="#9467bd", edgecolor="white", linewidth=0.5)
bars2 = ax.bar(x + width/2, qwen_false_stop, width, label="qwen2.5:1.5b", color="#8c564b", edgecolor="white", linewidth=0.5)
ax.set_ylabel("False Stop Rate (%)", fontsize=11)
ax.set_xticks(x)
ax.set_xticklabels(configs, fontsize=9)
ax.set_ylim(0, 20)
ax.legend(fontsize=9)
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.set_title("False Stop Rate (Lower is Better)", fontsize=12, fontweight="bold")
for bar in bars1 + bars2:
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
            f"{bar.get_height():.1f}", ha="center", va="bottom", fontsize=7)

fig.suptitle("Safety Rule Governance: Approved vs Ungoverned Discovered Rules", fontsize=14, fontweight="bold")
plt.tight_layout(rect=[0, 0, 1, 0.96])

out = os.path.join(os.path.dirname(__file__), "..", "..", "figures", "governance_comparison.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
plt.savefig(out, dpi=150, bbox_inches="tight")
print(f"Saved → {out}")
