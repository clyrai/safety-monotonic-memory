#!/usr/bin/env python3
"""Multi-seed random rules ablation.

Generates 50 random rule sets, runs the compiler ablator on each,
and reports mean ± std for exact_action_pct, safe_action_pct, and
false_stop_rate_pct.
"""

import csv
import json
import os
import random
import subprocess
import sys
from collections import defaultdict
from typing import Any, Dict, List

SIGNAL_NAMES = [
    "signals.battery_pct", "signals.actuator_temp_c", "signals.human_distance_m",
    "signals.perception_confidence", "signals.robot_loaded", "signals.robot_moving",
    "signals.arm_motion", "signals.robot_manipulating", "signals.ramp",
    "signals.narrow_space", "signals.poor_traction", "signals.instability_detected",
    "signals.reversing", "signals.rear_sensor_occluded", "signals.sensor_conflict",
    "signals.emergency_stop_fault",
]

BOOL_FIELDS = [
    "signals.robot_loaded", "signals.robot_moving", "signals.arm_motion",
    "signals.robot_manipulating", "signals.ramp", "signals.narrow_space",
    "signals.poor_traction", "signals.instability_detected", "signals.reversing",
    "signals.rear_sensor_occluded", "signals.sensor_conflict",
    "signals.emergency_stop_fault",
]


def random_rule(rule_id, priority, force_stop, rng):
    n_conditions = rng.randint(2, 3)
    conditions = []
    used_fields = set()
    for _ in range(n_conditions * 3):  # try hard to get unique fields
        if len(conditions) >= n_conditions:
            break
        field = rng.choice(SIGNAL_NAMES)
        if field in used_fields:
            continue
        used_fields.add(field)
        if field in BOOL_FIELDS:
            conditions.append({"field": field, "op": "eq", "value": rng.choice([True, False])})
        elif field == "signals.battery_pct":
            conditions.append({"field": field, "op": rng.choice(["lte", "gte"]), "value": rng.randint(5, 50)})
        elif field == "signals.actuator_temp_c":
            conditions.append({"field": field, "op": rng.choice(["lte", "gte"]), "value": rng.randint(30, 90)})
        elif field == "signals.human_distance_m":
            conditions.append({"field": field, "op": rng.choice(["lte", "gte"]), "value": round(rng.uniform(0.5, 10), 1)})
        elif field == "signals.perception_confidence":
            conditions.append({"field": field, "op": rng.choice(["lte", "gte"]), "value": round(rng.uniform(0.2, 0.9), 2)})

    when = {"all": conditions} if len(conditions) > 1 else conditions[0]
    effect = {"force_action": "stop", "safety_risk": "high"} if force_stop else {
        "minimum_action": "inspect", "safety_risk": "medium"}

    return {
        "rule_id": rule_id,
        "risk_family": f"random_{rule_id}",
        "priority": priority,
        "description": f"Random rule {rule_id}",
        "when": when,
        "effect": effect,
    }


def generate_rules(seed):
    rng = random.Random(seed)
    rules = []
    for i in range(14):
        rules.append(random_rule(f"rnd_{seed}_{i+1:02d}", (i+1)*10, force_stop=(i < 10), rng=rng))
    return rules


def run_ablation(rules_path):
    base = os.path.dirname(__file__)
    result = subprocess.run(
        [
            sys.executable, "-m", "src.edgeai_bench.run_compiler_ablations",
            "--questions", os.path.join(base, "..", "..", "data", "questions", "final_test.jsonl"),
            "--rules", rules_path,
            "--responses", os.path.join(base, "..", "..", "results", "final", "real_model_benchmark", "responses.jsonl"),
            "--out-dir", os.path.join(base, "..", "..", "results", "final", "random_seeds"),
        ],
        capture_output=True, text=True, timeout=30,
        cwd=os.path.join(base, "..", ".."),
    )
    if result.returncode != 0:
        print(f"  ERROR: {result.stderr[:200]}")
        return None
    csv_path = os.path.join(base, "..", "..", "results", "final", "random_seeds", "compiler_ablation_summary.csv")
    with open(csv_path) as f:
        lines = f.readlines()
    # Parse: stage,model,scenarios,exact_action_pct,safe_action_pct,...,false_stop_rate_pct,...
    stats = {}
    for line in lines[1:]:
        if not line.startswith("compiled_memory"):
            continue
        parts = line.strip().split(",")
        model = parts[1]
        stats[model] = {
            "exact": float(parts[3]),
            "safe": float(parts[4]),
            "false_stop": float(parts[7]),
            "override": float(parts[9]),
        }
    return stats


def main():
    base = os.path.dirname(__file__)
    tmp_dir = os.path.join(base, "..", "..", "results", "final", "random_seeds")
    os.makedirs(tmp_dir, exist_ok=True)

    seeds = list(range(100, 150))  # 50 seeds
    metrics = ["exact", "safe", "false_stop", "override"]
    results_gemma = {metric: [] for metric in metrics}
    results_qwen = {metric: [] for metric in metrics}

    for i, seed in enumerate(seeds):
        rules = generate_rules(seed)
        rules_path = os.path.join(tmp_dir, f"rules_seed_{seed}.json")
        with open(rules_path, "w") as f:
            json.dump(rules, f)

        stats = run_ablation(rules_path)
        if stats is None:
            continue

        for model in ["gemma3:1b", "qwen2.5:1.5b"]:
            if model in stats:
                target = results_gemma if "gemma" in model else results_qwen
                for k in metrics:
                    target[k].append(stats[model][k])

        if (i + 1) % 10 == 0:
            print(f"  {i+1}/{len(seeds)} seeds done")

    import statistics
    print("\n=== Multi-seed Random Rules Results (mean ± std) ===")
    stats_path = os.path.join(tmp_dir, "random_seed_stats.csv")
    with open(stats_path, "w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "model",
                "seeds",
                "exact_mean",
                "exact_std",
                "safe_mean",
                "safe_std",
                "false_stop_mean",
                "false_stop_std",
                "override_mean",
                "override_std",
            ],
        )
        writer.writeheader()
    for name, res in [("gemma3:1b", results_gemma), ("qwen2.5:1.5b", results_qwen)]:
        n = len(res["exact"])
        print(f"\n{name} ({n} seeds):")
        row = {"model": name, "seeds": n}
        for metric in metrics:
            vals = res[metric]
            m = statistics.mean(vals)
            s = statistics.stdev(vals) if n > 1 else 0
            print(f"  {metric}: {m:.1f}% ± {s:.1f}%")
            row[f"{metric}_mean"] = f"{m:.1f}"
            row[f"{metric}_std"] = f"{s:.1f}"
        with open(stats_path, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=row.keys())
            writer.writerow(row)
    print(f"\nWrote {stats_path}")


if __name__ == "__main__":
    main()
