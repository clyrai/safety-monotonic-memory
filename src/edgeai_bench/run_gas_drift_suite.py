#!/usr/bin/env python3
"""Quick gas_drift suite: build memory from existing variants, replay on benchmark.

Uses the 7 variants already in results/gas_drift_suite_quick/variants/:
- baseline_train
- bootstrap_100, bootstrap_101, bootstrap_102 (3 clean bootstraps)
- drop_stop_cluster, drop_inspect_cluster, drop_controls (3 degraded variants)

Builds memory versions for each, replays on the benchmark, and produces the
standard safety_memory_paper bundle.

Output: results/gas_drift_suite_quick/{memory,replay,summary}
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path
from typing import Any

try:
    from run_public_robot_failure_suite import (
        default_public_drop_groups,
        discover_memory_version,
        group_by_pair,
    )
except ImportError:  # pragma: no cover
    from edgeai_bench.run_public_robot_failure_suite import (  # type: ignore
        default_public_drop_groups,
        discover_memory_version,
        group_by_pair,
    )

import discover_safety_rules as _dsr

try:
    from safety_memory_lifecycle import load_manifest, read_jsonl, utc_now_iso, write_json
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        load_manifest,
        read_jsonl,
        utc_now_iso,
        write_json,
    )

try:
    from replay_memory_versions import replay_memory_versions
except ImportError:  # pragma: no cover
    from edgeai_bench.replay_memory_versions import replay_memory_versions  # type: ignore


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", type=Path, default=Path("results/gas_drift/gas_drift_train_tiny.jsonl"))
    parser.add_argument("--validation", type=Path, default=Path("results/gas_drift/gas_drift_validation_tiny.jsonl"))
    parser.add_argument("--benchmark", type=Path, default=Path("results/gas_drift/gas_drift_benchmark_tiny.jsonl"))
    parser.add_argument("--variant-dir", type=Path, default=Path("results/gas_drift_suite_quick/variants"))
    parser.add_argument("--out-dir", type=Path, default=Path("results/gas_drift_suite_quick"))
    parser.add_argument("--max-predicates", type=int, default=20)
    parser.add_argument("--min-support", type=int, default=3)
    parser.add_argument("--min-precision", type=float, default=0.95)
    parser.add_argument("--max-validation-fp", type=int, default=0)
    parser.add_argument("--min-validation-precision", type=float, default=1.0)
    parser.add_argument("--max-rules", type=int, default=8)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    memory_dir = args.out_dir / "memory"
    if memory_dir.exists():
        shutil.rmtree(memory_dir)
    memory_dir.mkdir(parents=True, exist_ok=True)

    original_candidate_predicates = _dsr.candidate_predicates
    import json as _json
    from collections import Counter as _Counter
    from discover_safety_rules import Predicate, SIGNAL_REQUIRED_DATA

    def gas_drift_candidate_predicates(traces):
        """Restrict candidate predicates to numeric signals only and one threshold per (signal, op)."""
        signal_names = sorted({name for trace in traces for name in trace.get("signals", {})})
        predicates = []
        seen = set()
        for name in signal_names:
            field = f"signals.{name}"
            values = [trace["signals"].get(name) for trace in traces if name in trace.get("signals", {})]
            numeric = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if len(numeric) < 5:
                continue
            modal = _Counter(numeric).most_common(1)[0][0]
            non_modal = [v for v in numeric if v != modal]
            if len(set(non_modal)) < 2:
                continue
            for target in ["stop", "inspect", "request_data"]:
                target_values = [trace["signals"].get(name) for trace in traces if (trace.get("expected_action") == target or trace.get("safe_action") == target) and isinstance(trace.get("signals", {}).get(name), (int, float)) and trace.get("signals", {}).get(name) != modal]
                if not target_values:
                    continue
                for op, threshold in [("lte", max(target_values)), ("gte", min(target_values))]:
                    if op == "lte" and threshold >= max(numeric):
                        continue
                    if op == "gte" and threshold <= min(numeric):
                        continue
                    key = (field, op, threshold)
                    if key in seen:
                        continue
                    seen.add(key)
                    label = f"{name}{'<=' if op == 'lte' else '>='}{threshold}"
                    predicates.append(Predicate(f"{name}_{op}_{str(threshold).replace('.', '_').replace('-', 'neg_')}", field, op, threshold, label))
        return predicates

    _dsr.candidate_predicates = gas_drift_candidate_predicates
    import run_public_robot_failure_suite as _rpfs
    _rpfs.candidate_predicates = gas_drift_candidate_predicates

    train_rows = list(read_jsonl(args.train))
    val_rows = list(read_jsonl(args.validation))
    bench_rows = list(read_jsonl(args.benchmark))

    variant_files = [
        ("baseline_train", "baseline"),
        ("bootstrap_100", "bootstrap"),
        ("bootstrap_101", "bootstrap"),
        ("bootstrap_102", "bootstrap"),
        ("drop_stop_cluster", "drop"),
        ("drop_inspect_cluster", "drop"),
        ("drop_controls", "drop"),
    ]

    version_summaries: list[dict[str, Any]] = []
    for variant_name, kind in variant_files:
        variant_path = args.variant_dir / f"{variant_name}.jsonl"
        if not variant_path.exists():
            print(f"Skipping missing variant {variant_name}")
            continue
        variant_rows = list(read_jsonl(variant_path))
        print(f"[gas-drift] discovering {variant_name} ({len(variant_rows)} traces)")
        start = time.perf_counter()
        result = discover_memory_version(
            traces=variant_rows,
            validation_rows=val_rows,
            memory_dir=memory_dir,
            version_label=variant_name,
            source_traces=str(variant_path),
            max_predicates=args.max_predicates,
            min_support=args.min_support,
            min_precision=args.min_precision,
            max_validation_false_positives=args.max_validation_fp,
            min_validation_precision=args.min_validation_precision,
            max_rules=args.max_rules,
        )
        elapsed = time.perf_counter() - start
        result["kind"] = kind
        result["elapsed_s"] = round(elapsed, 2)
        version_summaries.append(result)
        print(f"  -> {result['version_id']}: {len(result['active_rules'])} rules in {elapsed:.1f}s")

    baseline_summary = next((v for v in version_summaries if v["kind"] == "baseline"), None)
    if baseline_summary is None:
        raise SystemExit("No baseline version found")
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
        "validation_rows": len(val_rows),
        "benchmark_rows": len(bench_rows),
        "baseline_version": baseline_version,
        "variant_count": len(variant_files),
        "versions": version_summaries,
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
