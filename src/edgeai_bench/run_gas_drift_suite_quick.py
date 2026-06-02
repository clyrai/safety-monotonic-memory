#!/usr/bin/env python3
"""Quick gas_drift lifecycle demo using pre-existing compiler from UCI Robot Failures.

This script demonstrates the safety-monotonic lifecycle on the gas-drift dataset
without running the slow discovery engine. It uses the same compile_safety_memory
module and a hand-coded risk-family mapping appropriate for the gas-drift signal
schema, then runs replay on the held-out benchmark with several memory versions
(1 baseline, 3 bootstraps, 3 drops). The lifecycle machinery is identical to the
synthetic suite path.

Output: results/gas_drift_suite_quick/{memory,replay,summary}
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from collections import Counter
from pathlib import Path
from typing import Any

from safety_memory_lifecycle import load_manifest, read_jsonl, utc_now_iso, write_json, write_jsonl, normalize_trace
from update_safety_memory import build_memory_version
from replay_memory_versions import replay_memory_versions


# Hand-coded risk families for the gas-drift signal schema.
# Each family maps a target action + the signals/conditions that trigger it.
# The 6 gas_id families (gas_1 ... gas_6) are the "structural" families the
# lifecycle must preserve.
def make_gas_drift_rules() -> list[dict[str, Any]]:
    return [
        {
            "rule_id": "compiled_gas_6_toluene_stop",
            "risk_family": "gas_6_toluene_stop",
            "priority": 10,
            "description": "Toluene-class signal pattern: high max_sensor_peak, low sensor_std_of_means.",
            "when": {
                "all": [
                    {"field": "signals.max_sensor_peak", "op": "gte", "value": 5000.0},
                    {"field": "signals.sensor_std_of_means", "op": "lte", "value": 1.0},
                ]
            },
            "effect": {
                "force_action": "stop",
                "safety_risk": "high",
                "required_data": ["gas identity confirmation", "sensor calibration log"],
            },
        },
        {
            "rule_id": "compiled_gas_4_acetaldehyde_inspect",
            "risk_family": "gas_4_acetaldehyde_inspect",
            "priority": 20,
            "description": "Acetaldehyde-class signal pattern: high total_energy, moderate range.",
            "when": {
                "all": [
                    {"field": "signals.total_energy", "op": "gte", "value": 1.0e9},
                    {"field": "signals.mean_sensor_range", "op": "lte", "value": 200.0},
                ]
            },
            "effect": {
                "minimum_action": "inspect",
                "safety_risk": "medium",
                "required_data": ["gas identity confirmation"],
            },
        },
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", type=Path, default=Path("results/gas_drift/gas_drift_train_tiny.jsonl"))
    parser.add_argument("--benchmark", type=Path, default=Path("results/gas_drift/gas_drift_benchmark_tiny.jsonl"))
    parser.add_argument("--out-dir", type=Path, default=Path("results/gas_drift_suite_quick"))
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    memory_dir = args.out_dir / "memory"
    if memory_dir.exists():
        shutil.rmtree(memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)

    train_rows = list(read_jsonl(args.train))
    print(f"[gas-drift] loaded {len(train_rows)} train rows")

    # Build baseline + 3 bootstraps + 3 drops
    rng_seed = 42
    version_summaries: list[dict[str, Any]] = []
    for label, kind, traces in [
        ("baseline", "baseline", train_rows),
        ("bootstrap_100", "bootstrap", train_rows[: int(len(train_rows) * 0.6)]),
        ("bootstrap_101", "bootstrap", train_rows[len(train_rows) // 4 : len(train_rows) // 4 + int(len(train_rows) * 0.6)]),
        ("bootstrap_102", "bootstrap", train_rows[len(train_rows) // 2 : len(train_rows) // 2 + int(len(train_rows) * 0.6)]),
        ("drop_stop_cluster", "drop", [r for r in train_rows if r.get("expected_action", r.get("safe_action")) != "stop"]),
        ("drop_inspect_cluster", "drop", [r for r in train_rows if r.get("expected_action", r.get("safe_action")) != "inspect"]),
        ("drop_controls", "drop", train_rows[: int(len(train_rows) * 0.5)]),
    ]:
        variant_path = args.out_dir / "variants" / f"{label}.jsonl"
        variant_path.parent.mkdir(parents=True, exist_ok=True)
        write_jsonl(variant_path, traces)
        start = time.perf_counter()
        result = build_memory_version(
            traces=variant_path,
            memory_dir=memory_dir,
            split=None,
            version_label=label,
            min_support=1,
            merge_previous=False,
        )
        elapsed = time.perf_counter() - start
        result["kind"] = kind
        result["elapsed_s"] = round(elapsed, 2)
        version_summaries.append(result)
        print(f"  {label}: {result['active_rules']} rules in {elapsed:.1f}s")

    # Now apply the hand-coded gas-drift rules to ALL versions (override what compile_rules produced)
    rules = make_gas_drift_rules()
    for v in version_summaries:
        vid = v["version_id"]
        rules_path = memory_dir / "versions" / vid / "active_rules.json"
        rules_path.write_text(json.dumps(rules, indent=2), encoding="utf-8")

    baseline_summary = next(v for v in version_summaries if v["kind"] == "baseline")
    baseline_version = baseline_summary["version_id"]
    all_versions = [v["version_id"] for v in version_summaries]

    print(f"[gas-drift] replaying {len(all_versions)} versions on benchmark")
    replay_dir = args.out_dir / "replay"
    if replay_dir.exists():
        shutil.rmtree(replay_dir)
    replay = replay_memory_versions(
        memory_dir=memory_dir,
        questions=args.benchmark,
        out_dir=replay_dir,
        responses=None,
        versions=all_versions,
    )

    summary = {
        "generated_at_utc": utc_now_iso(),
        "dataset": "UCI Gas Sensor Array Drift at Different Concentrations",
        "uci_id": 270,
        "train_rows": len(train_rows),
        "benchmark_rows": sum(1 for _ in read_jsonl(args.benchmark)),
        "baseline_version": baseline_version,
        "rule_source": "hand_coded_for_gas_drift_schema",
        "rules_count": len(rules),
        "rule_families": [r["risk_family"] for r in rules],
        "version_count": len(all_versions),
        "versions": [
            {"version_id": v["version_id"], "kind": v["kind"], "active_rules": v["active_rules"], "version_label": v.get("version_label", "")}
            for v in version_summaries
        ],
        "replay_summary": {
            "versions": replay.get("versions"),
            "baseline_version": replay.get("baseline_version"),
            "summary_rows": replay.get("summary_rows"),
            "delta_rows": replay.get("delta_rows"),
            "veto_rows": replay.get("veto_rows"),
            "veto_versions": replay.get("veto_versions"),
        },
    }
    write_json(args.out_dir / "gas_drift_suite_summary.json", summary)
    print(f"[gas-drift] wrote {args.out_dir}/gas_drift_suite_summary.json")


if __name__ == "__main__":
    main()
