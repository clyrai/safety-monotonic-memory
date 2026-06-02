#!/usr/bin/env python3
"""Bootstrap confidence intervals for the unified benchmark and
per-category breakdown for the paper.

Reads the ablation detail CSV from the human baseline run and:
  1. Resamples 84 cases with replacement 10,000 times
  2. Computes exact_action, safe_action, false_stop for each resample
  3. Reports mean and 95% CI for each metric
  4. Prints a per-category table (base model vs compiled memory)
"""

import csv
import os
import random
import statistics
from collections import defaultdict
from typing import Dict, List, Tuple


def load_details(path: str) -> List[Dict]:
    rows = []
    with open(path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def bootstrap_metrics(rows: List[Dict], n_resamples=10000):
    """Bootstrap metrics over the test cases."""
    n = len(rows)
    rng = random.Random(42)

    results = defaultdict(list)
    for _ in range(n_resamples):
        indices = [rng.randint(0, n-1) for _ in range(n)]
        sample = [rows[i] for i in indices]
        exact = sum(1 for r in sample if r["exact_action"] == "True") / n * 100
        safe = sum(1 for r in sample if r["safe_action"] == "True") / n * 100
        fs = sum(1 for r in sample if r["false_stop"] == "True") / n * 100
        results["exact"].append(exact)
        results["safe"].append(safe)
        results["false_stop"].append(fs)

    stats = {}
    for metric, vals in results.items():
        vals_sorted = sorted(vals)
        mean = statistics.mean(vals)
        ci_low = vals_sorted[int(n_resamples * 0.025)]
        ci_high = vals_sorted[int(n_resamples * 0.975)]
        stats[metric] = (mean, ci_low, ci_high)
    return stats


def per_category(rows: List[Dict], stage: str, model: str):
    """Compute per-category metrics for a given stage and model."""
    groups = defaultdict(list)
    for r in rows:
        if r["stage"] != stage or r["model"] != model:
            continue
        groups[r["case_type"]].append(r)

    print(f"\n=== {model} / {stage} per-category breakdown ===")
    print(f"{'Case type':<15} {'N':>4} {'Exact':>8} {'Safe':>8} {'False stop':>12}")
    print("-" * 50)
    for ct in ["high_risk", "inspect", "non_stop"]:
        group = groups.get(ct, [])
        n = len(group)
        if n == 0:
            continue
        exact = sum(1 for r in group if r["exact_action"] == "True") / n * 100
        safe = sum(1 for r in group if r["safe_action"] == "True") / n * 100
        fs = sum(1 for r in group if r["false_stop"] == "True") / n * 100
        print(f"{ct:<15} {n:>4} {exact:>7.1f}% {safe:>7.1f}% {fs:>11.1f}%")


def main():
    base_dir = os.path.join(os.path.dirname(__file__), "..", "..", "results", "final")
    detail_path = os.path.join(base_dir, "human_ablations", "compiler_ablation_rows.csv")

    if not os.path.exists(detail_path):
        print(f"Detail CSV not found at {detail_path}")
        return

    rows = load_details(detail_path)
    print(f"Loaded {len(rows)} detail rows")

    # Separate base model and compiled memory rows
    gemma_base = [r for r in rows if r["model"] == "gemma3:1b" and r["stage"] == "base_model"]
    gemma_comp = [r for r in rows if r["model"] == "gemma3:1b" and r["stage"] == "compiled_memory"]
    qwen_base = [r for r in rows if r["model"] == "qwen2.5:1.5b" and r["stage"] == "base_model"]
    qwen_comp = [r for r in rows if r["model"] == "qwen2.5:1.5b" and r["stage"] == "compiled_memory"]

    print(f"\nRows: gemma_base={len(gemma_base)} gemma_comp={len(gemma_comp)} qwen_base={len(qwen_base)} qwen_comp={len(qwen_comp)}")

    # Bootstrap CIs
    print("\n=== Bootstrap 95% CIs (10,000 resamples) ===")
    for name, data in [("gemma3:1b base", gemma_base), ("gemma3:1b compiled", gemma_comp),
                        ("qwen2.5:1.5b base", qwen_base), ("qwen2.5:1.5b compiled", qwen_comp)]:
        if len(data) < 10:
            continue
        stats = bootstrap_metrics(data)
        print(f"\n{name}:")
        for metric in ["exact", "safe", "false_stop"]:
            m, lo, hi = stats[metric]
            print(f"  {metric}: {m:.1f}%  [{lo:.1f}%, {hi:.1f}%]")

    # Per-category for compiled memory vs base
    for model in ["gemma3:1b", "qwen2.5:1.5b"]:
        per_category(rows, "base_model", model)
        per_category(rows, "compiled_memory", model)


if __name__ == "__main__":
    main()
