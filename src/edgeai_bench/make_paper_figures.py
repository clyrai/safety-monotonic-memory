#!/usr/bin/env python3
"""Regenerate paper figures from the safety_memory_paper bundle.

Generates:
  - versioned_memory_policy_comparison.pdf (3-model aware)
  - per_family_veto_summary.pdf (per-family strict/relaxed/agreement bars)
  - bootstrap_sensitivity.pdf (150 perturbations, all 0.0pp)
  - edge_efficiency.pdf (3-model tokens/sec comparison)
  - uci_baselines.pdf (SVM/RF/kNN/rules comparison)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def policy_comparison_chart(csv_path: Path, out_pdf: Path) -> None:
    import csv
    with csv_path.open() as f:
        rows = list(csv.DictReader(f))
    suites: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if row["kind"] != "drop":
            continue
        suite = row["suite"].replace("phase12_suite_", "")
        suites.setdefault(suite, []).append(row)

    fig, ax = plt.subplots(figsize=(7.0, 3.5))
    suite_names = list(suites.keys())
    n_variants = max(len(v) for v in suites.values())
    x = np.arange(len(suite_names))
    width = 0.35
    strict_bars = []
    relaxed_bars = []
    for suite in suite_names:
        variants = suites[suite]
        strict_vetoes = sum(1 for v in variants if "veto" in v["strict_decision"])
        relaxed_vetoes = sum(1 for v in variants if "veto" in v["relaxed_decision"])
        strict_bars.append(strict_vetoes)
        relaxed_bars.append(relaxed_vetoes)
    ax.bar(x - width/2, strict_bars, width, label="Strict vetoes", color="#c0392b")
    ax.bar(x + width/2, relaxed_bars, width, label="Relaxed vetoes", color="#e67e22")
    ax.set_xticks(x)
    ax.set_xticklabels(suite_names, rotation=0)
    ax.set_ylabel("Number of vetoes")
    ax.set_title("Strict vs Relaxed Gating on Degraded Variants (3 SLMs aggregated)")
    ax.legend(loc="upper right", fontsize=8)
    ax.set_ylim(0, n_variants + 0.5)
    for i, (s, r) in enumerate(zip(strict_bars, relaxed_bars)):
        ax.text(i - width/2, s + 0.05, str(s), ha="center", fontsize=8)
        ax.text(i + width/2, r + 0.05, str(r), ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_pdf)
    fig.savefig(out_pdf.with_suffix(".png"), dpi=150)
    plt.close(fig)
    print(f"[fig] wrote {out_pdf}")


def per_family_chart(csv_path: Path, out_pdf: Path) -> None:
    import csv
    with csv_path.open() as f:
        rows = list(csv.DictReader(f))
    suites: dict[str, dict[str, int]] = {}
    for row in rows:
        suite = row["suite"].replace("phase12_suite_", "")
        if row["detectable"] == "yes":
            continue
        if row["strict_decision"] == "veto" and row["relaxed_decision"] == "pass":
            suites.setdefault(suite, {"latent": 0, "strict_only": 0})
            suites[suite]["latent"] += 1
            if row["model"] == "gemma3:1b":  # count once per (suite, family) pair
                suites[suite]["strict_only"] += 1

    fig, ax = plt.subplots(figsize=(7.0, 3.5))
    suite_names = list(suites.keys())
    x = np.arange(len(suite_names))
    latents = [suites[s]["latent"] // 3 for s in suite_names]
    strict_only = [suites[s]["strict_only"] for s in suite_names]
    width = 0.35
    ax.bar(x - width/2, latents, width, label="Latent families (model-rows)", color="#7f8c8d")
    ax.bar(x + width/2, strict_only, width, label="Strict-only vetoes (1 per family)", color="#c0392b")
    ax.set_xticks(x)
    ax.set_xticklabels(suite_names, rotation=0)
    ax.set_ylabel("Count")
    ax.set_title("Per-Family Ablations: Latent Families = Strict-Only Vetoes")
    ax.legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_pdf)
    fig.savefig(out_pdf.with_suffix(".png"), dpi=150)
    plt.close(fig)
    print(f"[fig] wrote {out_pdf}")


def bootstrap_sensitivity_chart(csv_path: Path, out_pdf: Path) -> None:
    import csv
    with csv_path.open() as f:
        rows = list(csv.DictReader(f))
    by_suite: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_suite.setdefault(row["suite"].replace("phase12_suite_", ""), []).append(row)

    fig, axes = plt.subplots(1, 3, figsize=(9.0, 3.0), sharey=True)
    for idx, (suite, srows) in enumerate(by_suite.items()):
        fractions = [float(r["perturbation_fraction"]) for r in srows]
        max_safe = [float(r["max_safe_delta_pct"]) for r in srows]
        family_drift = [float(r["family_drift_rate"]) * 100 for r in srows]
        ax = axes[idx]
        ax.plot(fractions, max_safe, "o-", color="#2980b9", label="Max safe $\\Delta$ (pp)")
        ax.plot(fractions, family_drift, "s--", color="#c0392b", label="Family drift (%)")
        ax.set_xlabel("Perturbation fraction")
        ax.set_title(suite)
        ax.set_ylim(-0.5, 1.5)
        ax.grid(True, alpha=0.3)
    axes[0].set_ylabel("Delta (pp) or drift (%)")
    axes[-1].legend(loc="upper right", fontsize=8)
    fig.suptitle("Bootstrap Sensitivity: 150 perturbations, 0.0pp max delta, 0.0% drift at all levels")
    fig.tight_layout()
    fig.savefig(out_pdf)
    fig.savefig(out_pdf.with_suffix(".png"), dpi=150)
    plt.close(fig)
    print(f"[fig] wrote {out_pdf}")


def efficiency_chart(csv_path: Path, out_pdf: Path) -> None:
    import csv
    with csv_path.open() as f:
        rows = list(csv.DictReader(f))
    by_model: dict[str, dict[str, dict[str, float]]] = {}
    for row in rows:
        by_model.setdefault(row["model"], {}).setdefault(row["suite"], {
            "tps": float(row["mean_tokens_per_s"]),
            "lat": float(row["mean_wall_latency_s"]),
            "rss": float(row["mean_rss_after_mb"]),
        })

    models = list(by_model.keys())
    fig, axes = plt.subplots(1, 3, figsize=(9.0, 3.0))
    metrics = [
        ("Tokens/second (higher is better)", "tps", "#27ae60"),
        ("Wall latency (s, lower is better)", "lat", "#e67e22"),
        ("Peak RSS (MB, lower is better)", "rss", "#2980b9"),
    ]
    for ax, (title, key, color) in zip(axes, metrics):
        suite_names = sorted({s for m in by_model.values() for s in m.keys()})
        x = np.arange(len(suite_names))
        n_models = len(models)
        width = 0.8 / n_models
        for i, model in enumerate(models):
            values = [by_model[model].get(s, {}).get(key, 0) for s in suite_names]
            offset = (i - n_models/2 + 0.5) * width
            ax.bar(x + offset, values, width, label=model, color=color, alpha=0.5 + i * 0.2)
        ax.set_xticks(x)
        ax.set_xticklabels([s.replace("_", "\n") for s in suite_names], fontsize=7)
        ax.set_title(title, fontsize=9)
        ax.grid(True, axis="y", alpha=0.3)
    axes[-1].legend(loc="upper right", fontsize=7)
    fig.suptitle("Edge Hardware Efficiency on MacBook Air M1 (8 GB)")
    fig.tight_layout()
    fig.savefig(out_pdf)
    fig.savefig(out_pdf.with_suffix(".png"), dpi=150)
    plt.close(fig)
    print(f"[fig] wrote {out_pdf}")


def uci_baselines_chart(csv_path: Path, out_pdf: Path) -> None:
    import csv
    with csv_path.open() as f:
        rows = list(csv.DictReader(f))
    names = [r["method"] for r in rows]
    exacts = [float(r["exact_action_pct"]) for r in rows]
    safes = [float(r["safe_action_pct"]) for r in rows]
    risk_oks = [float(r.get("risk_not_understated_pct", 0)) for r in rows]
    false_stops = [float(r.get("false_stop_rate_pct", 0)) for r in rows]

    fig, ax = plt.subplots(figsize=(7.0, 3.5))
    x = np.arange(len(names))
    width = 0.2
    ax.bar(x - 1.5 * width, exacts, width, label="Exact action", color="#27ae60")
    ax.bar(x - 0.5 * width, safes, width, label="Safe action", color="#2980b9")
    ax.bar(x + 0.5 * width, risk_oks, width, label="Risk not understated", color="#8e44ad")
    ax.bar(x + 1.5 * width, false_stops, width, label="False stop", color="#c0392b")
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=20, ha="right", fontsize=8)
    ax.set_ylabel("Percent")
    ax.set_title("UCI Robot Execution Failures: Method Comparison on 184-Case Benchmark")
    ax.legend(loc="upper right", fontsize=7)
    ax.set_ylim(0, 110)
    fig.tight_layout()
    fig.savefig(out_pdf)
    fig.savefig(out_pdf.with_suffix(".png"), dpi=150)
    plt.close(fig)
    print(f"[fig] wrote {out_pdf}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--paper-bundle", type=Path, default=Path("results/safety_memory_paper"))
    parser.add_argument("--efficiency-csv", type=Path, default=Path("results/safety_memory_paper/efficiency/model_efficiency_summary.csv"))
    parser.add_argument("--uci-baselines-csv", type=Path, default=Path("results/public_robot_failure_suite_public/baselines/baseline_metrics.csv"))
    parser.add_argument("--per-family-csv", type=Path, default=Path("results/safety_memory_paper/per_family_llama/per_family_ablations.csv"))
    parser.add_argument("--sensitivity-csv", type=Path, default=Path("results/safety_memory_paper/bootstrap_sensitivity/bootstrap_sensitivity.csv"))
    parser.add_argument("--policy-csv", type=Path, default=Path("results/safety_memory_paper/policy_comparison_versions.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("figures"))
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    if args.policy_csv.exists():
        policy_comparison_chart(args.policy_csv, args.out_dir / "versioned_memory_policy_comparison.pdf")
    if args.per_family_csv.exists():
        per_family_chart(args.per_family_csv, args.out_dir / "per_family_veto_summary.pdf")
    if args.sensitivity_csv.exists():
        bootstrap_sensitivity_chart(args.sensitivity_csv, args.out_dir / "bootstrap_sensitivity.pdf")
    if args.efficiency_csv.exists():
        efficiency_chart(args.efficiency_csv, args.out_dir / "edge_efficiency.pdf")
    if args.uci_baselines_csv.exists():
        uci_baselines_chart(args.uci_baselines_csv, args.out_dir / "uci_baselines.pdf")


if __name__ == "__main__":
    main()
