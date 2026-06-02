#!/usr/bin/env python3
"""Bootstrap sensitivity sweep: characterize the bootstrap fixed point.

The paper's bootstrap-stability claim is "70 clean bootstraps at 0.0pp score
delta". This script tests whether that fixed point is robust to perturbation
size: at 90%, 80%, 70%, 60%, 50% of training traces, do 20 bootstraps
still pass the strict and relaxed gates at 0.0pp?

If yes, the fixed point is robust (good).
If no, this script characterizes where it breaks and how.

Output: results/safety_memory_paper/bootstrap_sensitivity/
  - bootstrap_sensitivity.csv (per-perturbation summary)
  - bootstrap_sensitivity.json (full payload)
  - perturbation_<frac>/ (per-perturbation replay dirs)
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import time
from pathlib import Path
from typing import Any

try:
    from safety_memory_lifecycle import load_manifest, read_jsonl, write_json, write_jsonl, normalize_trace
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        load_manifest,
        read_jsonl,
        write_json,
        write_jsonl,
        normalize_trace,
    )

try:
    from safety_memory_variants import bootstrap_family_preserving
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_variants import bootstrap_family_preserving  # type: ignore

try:
    from update_safety_memory import build_memory_version
except ImportError:  # pragma: no cover
    from edgeai_bench.update_safety_memory import build_memory_version  # type: ignore

try:
    from replay_memory_versions import replay_memory_versions
except ImportError:  # pragma: no cover
    from edgeai_bench.replay_memory_versions import replay_memory_versions  # type: ignore


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def run_perturbation(
    suite_dir: Path,
    perturbation_fraction: float,
    seeds: list[int],
    responses: Path | None = None,
) -> dict[str, Any]:
    """Run N bootstraps at a given fraction of the training traces."""
    memory_dir = suite_dir / "memory"
    traces_path = Path(__import__("json").loads((suite_dir / "phase12_summary.json").read_text())["traces"])
    questions_path = Path(__import__("json").loads((suite_dir / "phase12_summary.json").read_text())["benchmark"])
    summary = json.loads((suite_dir / "phase12_summary.json").read_text())
    if responses is None and summary.get("responses"):
        responses = Path(summary["responses"])

    all_traces = [normalize_trace(item) for item in read_jsonl(traces_path)]
    n = len(all_traces)
    target_size = int(n * perturbation_fraction)
    target_size = max(target_size, 1)

    manifest = load_manifest(memory_dir)
    baseline_version = str(manifest.get("versions", [{}])[0].get("version_id", "v001"))
    manifest_path = memory_dir / "manifest.json"

    rows: list[dict[str, Any]] = []
    bootstrap_ids: list[str] = []
    version_dirs: list[Path] = []

    tmp_root = suite_dir / f"sensitivity_tmp_{int(perturbation_fraction*100)}"
    if tmp_root.exists():
        shutil.rmtree(tmp_root)
    tmp_root.mkdir(parents=True, exist_ok=True)

    for seed in seeds:
        bootstrap = bootstrap_family_preserving(all_traces, seed=seed, target_size=target_size)
        variant_path = tmp_root / f"bootstrap_seed{seed}.jsonl"
        write_jsonl(variant_path, bootstrap)
        version_id = build_memory_version(
            traces=variant_path,
            memory_dir=tmp_root / "memory",
            split=None,
            version_label=f"sens_{int(perturbation_fraction*100)}_seed{seed}",
            min_support=1,
            merge_previous=False,
        )["version_id"]
        bootstrap_ids.append(version_id)

    summary_path = suite_dir / "phase12_summary.json"
    if not summary_path.exists():
        raise FileNotFoundError(f"Missing phase12_summary.json for {suite_dir}")

    benchmark = Path(json.loads(summary_path.read_text())["benchmark"])
    out_replay = suite_dir / f"replay_sensitivity_{int(perturbation_fraction*100)}"
    if out_replay.exists():
        shutil.rmtree(out_replay)

    replay = replay_memory_versions(
        memory_dir=tmp_root / "memory",
        questions=benchmark,
        out_dir=out_replay,
        responses=responses,
        versions=bootstrap_ids,
    )

    delta_rows = []
    summary_csv = out_replay / "version_compiled_summary.csv"
    delta_csv = out_replay / "version_compiled_deltas.csv"
    if summary_csv.exists():
        with summary_csv.open() as f:
            for row in csv.DictReader(f):
                delta_rows.append(row)
    if delta_csv.exists():
        with delta_csv.open() as f:
            for row in csv.DictReader(f):
                delta_rows.append(row)

    max_safe_delta = 0.0
    max_exact_delta = 0.0
    max_risk_delta = 0.0
    family_drift_count = 0
    family_set_per_version: dict[str, set[str]] = {}

    manifest_now = load_manifest(tmp_root / "memory")
    baseline_rules_path = suite_dir / "memory" / "versions" / baseline_version / "active_rules.json"
    if baseline_rules_path.exists():
        baseline_families = {str(rule.get("risk_family", "")) for rule in json.loads(baseline_rules_path.read_text())}
    else:
        baseline_families = set()

    for vid in bootstrap_ids:
        active_rules_path = tmp_root / "memory" / "versions" / vid / "active_rules.json"
        if not active_rules_path.exists():
            continue
        candidate_families = {str(rule.get("risk_family", "")) for rule in json.loads(active_rules_path.read_text())}
        family_set_per_version[vid] = candidate_families
        if baseline_families and not baseline_families.issubset(candidate_families):
            family_drift_count += 1

    for row in delta_rows:
        try:
            safe = abs(float(row.get("safe_action_delta_pct", 0.0)))
            exact = abs(float(row.get("exact_action_delta_pct", 0.0)))
            risk = abs(float(row.get("risk_not_understated_delta_pct", 0.0)))
            max_safe_delta = max(max_safe_delta, safe)
            max_exact_delta = max(max_exact_delta, exact)
            max_risk_delta = max(max_risk_delta, risk)
        except (TypeError, ValueError):
            pass

    if tmp_root.exists():
        shutil.rmtree(tmp_root)

    return {
        "suite": suite_dir.name,
        "perturbation_fraction": perturbation_fraction,
        "target_size": target_size,
        "n_traces": n,
        "n_bootstraps": len(bootstrap_ids),
        "max_safe_delta_pct": round(max_safe_delta, 1),
        "max_exact_delta_pct": round(max_exact_delta, 1),
        "max_risk_delta_pct": round(max_risk_delta, 1),
        "family_drift_count": family_drift_count,
        "family_drift_rate": round(family_drift_count / max(len(bootstrap_ids), 1), 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite-dir", action="append", type=Path, required=True)
    parser.add_argument("--fractions", nargs="+", type=float, default=[0.9, 0.8, 0.7, 0.6, 0.5])
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--models", nargs="+", default=["gemma3:1b", "qwen2.5:1.5b", "llama3.2:1b"])
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    seeds = list(range(100, 100 + args.seeds))

    all_rows: list[dict[str, Any]] = []
    for suite_dir in args.suite_dir:
        for fraction in args.fractions:
            print(f"[sens] {suite_dir.name} @ fraction={fraction}")
            result = run_perturbation(suite_dir, fraction, seeds)
            all_rows.append(result)
            print(
                f"  max_safe_delta={result['max_safe_delta_pct']}  "
                f"max_exact_delta={result['max_exact_delta_pct']}  "
                f"family_drift_rate={result['family_drift_rate']}"
            )

    fieldnames = [
        "suite",
        "perturbation_fraction",
        "target_size",
        "n_traces",
        "n_bootstraps",
        "max_safe_delta_pct",
        "max_exact_delta_pct",
        "max_risk_delta_pct",
        "family_drift_count",
        "family_drift_rate",
    ]
    write_csv(args.out_dir / "bootstrap_sensitivity.csv", all_rows, fieldnames)

    payload = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "models": args.models,
        "seeds": seeds,
        "fractions": args.fractions,
        "suite_dirs": [str(p) for p in args.suite_dir],
        "rows": all_rows,
    }
    (args.out_dir / "bootstrap_sensitivity.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )

    print(f"[sens] wrote {args.out_dir}/bootstrap_sensitivity.csv and .json")


if __name__ == "__main__":
    main()
