#!/usr/bin/env python3
"""Generate clean, readable figures for the versioned-memory paper."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# ── Style Configuration ──────────────────────────────────────────────────────
# Focus on readability: large fonts, high contrast, minimal ink.
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 14,
    "axes.titlesize": 16,
    "axes.titleweight": "bold",
    "axes.labelsize": 14,
    "xtick.labelsize": 13,
    "ytick.labelsize": 13,
    "legend.fontsize": 13,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "axes.grid": False,
})

COLORS = {
    "blue": "#2563EB",
    "blue_light": "#DBEAFE",
    "green": "#16A34A",
    "green_light": "#DCFCE7",
    "amber": "#D97706",
    "amber_light": "#FEF3C7",
    "red": "#DC2626",
    "red_light": "#FEE2E2",
    "purple": "#7C3AED",
    "purple_light": "#EDE9FE",
    "slate": "#64748B",
    "slate_light": "#F1F5F9",
    "orange": "#F97316",
    "orange_light": "#FFEDD5",
    "text": "#111827",
    "muted": "#4B5563",
}


def read_csv_rows(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def save_fig(fig: plt.Figure, out: Path) -> None:
    base = out.with_suffix("") if out.suffix else out
    base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(base.with_suffix(".pdf"), bbox_inches="tight")
    fig.savefig(base.with_suffix(".png"), dpi=300, bbox_inches="tight")
    plt.close(fig)


# ── Figure 1: Lifecycle Flowchart ────────────────────────────────────────────
def make_overview_figure(out: Path) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 2.8))
    ax.set_xlim(0, 10.5)
    ax.set_ylim(0, 2.8)
    ax.axis("off")

    # Clean title/subtitle.
    fig.text(0.02, 0.91, "Safety-Monotonic Versioned Memory", fontsize=17, fontweight="bold", color=COLORS["text"])
    fig.text(0.02, 0.84, "Trace-to-rule compilation, versioned replay, and regression gating", fontsize=10.5, color=COLORS["muted"])

    # Compact pipeline.
    stages = [
        ("Trace Ingestion", COLORS["blue_light"], COLORS["blue"]),
        ("Rule Discovery", COLORS["green_light"], COLORS["green"]),
        ("Versioned Memory", COLORS["amber_light"], COLORS["amber"]),
        ("Replay & Gate", COLORS["purple_light"], COLORS["purple"]),
        ("Update Decision", COLORS["slate_light"], COLORS["slate"]),
    ]

    box_w = 1.73
    box_h = 0.72
    gap = 0.28
    start_x = 0.25
    y = 1.34

    for i, (title, fill, edge) in enumerate(stages):
        x = start_x + i * (box_w + gap)
        ax.add_patch(FancyBboxPatch((x, y), box_w, box_h, boxstyle="round,pad=0.012", lw=1.0, edgecolor=edge, facecolor=fill))
        ax.add_patch(plt.Rectangle((x, y + box_h - 0.03), box_w, 0.03, facecolor=edge, edgecolor="none"))
        ax.text(x + box_w / 2, y + box_h / 2, title, ha="center", va="center", fontsize=10.5, fontweight="600", color=COLORS["text"])

        if i < len(stages) - 1:
            ax.add_patch(FancyArrowPatch((x + box_w, y + box_h / 2), (x + box_w + gap, y + box_h / 2), arrowstyle="-|>", mutation_scale=10, lw=1.0, color=COLORS["slate"]))

    # Public validation callout.
    ax.add_patch(FancyBboxPatch((3.25, 0.22), 4.0, 0.52, boxstyle="round,pad=0.01", lw=0.9, edgecolor=COLORS["blue"], facecolor=COLORS["blue_light"], linestyle="--"))
    ax.text(5.25, 0.50, "Public UCI Validation", ha="center", va="center", fontsize=9.5, fontweight="600", color=COLORS["blue"])
    ax.text(5.25, 0.33, "Same lifecycle on real robot sensor traces", ha="center", va="center", fontsize=8.5, color=COLORS["muted"])
    ax.add_patch(FancyArrowPatch((5.25, y), (5.25, 0.74), arrowstyle="-|>", mutation_scale=8, lw=0.8, color=COLORS["blue"], linestyle="--"))

    save_fig(fig, out)


# ── Figure 2: Policy Comparison ──────────────────────────────────────────────
def make_policy_figure(out: Path, suite_rollup_csv: Path) -> None:
    rows = read_csv_rows(suite_rollup_csv)
    suite_map = {row["suite"]: row for row in rows}
    suites = ["phase12_suite_final_50", "phase12_suite_blind", "phase12_suite_mujoco_blind"]
    labels = ["Final Test", "Blind Test", "MuJoCo Blind"]

    relaxed = [float(suite_map[s]["relaxed_veto_versions"]) for s in suites]
    strict_only = [float(suite_map[s]["strict_only_veto_versions"]) for s in suites]

    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(labels))
    width = 0.6

    # Stacked bars
    p1 = ax.bar(x, relaxed, width, color=COLORS["amber"], edgecolor="white", label="Relaxed Veto")
    p2 = ax.bar(x, strict_only, width, bottom=relaxed, color=COLORS["red"], edgecolor="white", label="Strict-Only Veto")

    # Labels on bars
    for i, (r, s) in enumerate(zip(relaxed, strict_only)):
        if r > 0:
            ax.text(i, r / 2, f"{int(r)}", ha="center", va="center", color="white", fontweight="bold", fontsize=14)
        if s > 0:
            ax.text(i, r + s / 2, f"{int(s)}", ha="center", va="center", color="white", fontweight="bold", fontsize=14)
        ax.text(i, r + s + 0.15, f"{int(r+s)}", ha="center", va="bottom", color=COLORS["text"], fontweight="bold", fontsize=14)

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Degraded Versions Vetoed")
    ax.set_ylim(0, 4.5)
    ax.legend(loc="upper right", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)

    save_fig(fig, out)


# ── Figure 3: Public UCI Validation ──────────────────────────────────────────
def make_public_uci_figure(out: Path, summary_json: Path, compiled_summary_csv: Path) -> None:
    summary = read_json(summary_json)
    rows = read_csv_rows(compiled_summary_csv)
    by_version = {row["version_id"]: row for row in rows}

    baseline = by_version["v001"]
    ablation = by_version["v012"]
    ablation_label = next((row["version_label"] for row in summary["versions"] if row["version_id"] == "v012"), "drop_stop_cluster")

    metrics = ["safe_action_pct", "exact_action_pct", "risk_not_understated_pct"]
    metric_labels = ["Safe", "Exact", "Risk-ok"]
    baseline_vals = [float(baseline[m]) for m in metrics]
    ablation_vals = [float(ablation[m]) for m in metrics]

    fig, ax = plt.subplots(figsize=(8.2, 4.7))
    x = np.arange(len(metric_labels))
    width = 0.35

    p1 = ax.bar(x - width / 2, baseline_vals, width, color=COLORS["blue"], edgecolor="white", label="Baseline v001")
    p2 = ax.bar(x + width / 2, ablation_vals, width, color=COLORS["orange"], edgecolor="white", label=f"{ablation_label} (v012)")

    # Value labels
    for bar in p1 + p2:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, height + 0.8, f"{height:.1f}", ha="center", va="bottom", fontsize=11, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(metric_labels)
    ax.set_ylabel("Percentage")
    ax.set_ylim(0, 110)
    ax.set_title("Public UCI validation", loc="left")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.10), ncol=2, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)

    save_fig(fig, out)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parents[2] / "figures")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[2]
    out_dir = args.out_dir

    make_overview_figure(out_dir / "versioned_memory_overview")
    make_policy_figure(out_dir / "versioned_memory_policy_comparison", repo / "results" / "safety_memory_paper" / "suite_rollup.csv")
    make_public_uci_figure(
        out_dir / "public_uci_validation",
        repo / "results" / "public_robot_failure_suite_public" / "public_failure_suite_summary.json",
        repo / "results" / "public_robot_failure_suite_public" / "replay" / "version_compiled_summary.csv",
    )

    print(f"Wrote figures to {out_dir}.")


if __name__ == "__main__":
    main()
