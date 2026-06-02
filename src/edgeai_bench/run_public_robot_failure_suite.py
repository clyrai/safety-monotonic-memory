#!/usr/bin/env python3
"""Run a generic versioned safety-memory regression suite on public robot data.

This runner is meant for laptop-only validation. It consumes the compact public
benchmark produced by `make_public_robot_failure_benchmark.py`, discovers small
executable rules from the training split, writes versioned snapshots, and then
replays every version on the held-out benchmark split.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

try:
    from discover_safety_rules import (
        candidate_predicates,
        candidate_to_rule,
        is_approved,
        memory_for_rule,
        select_non_redundant,
        score_candidates,
        write_csv as write_discovery_csv,
        write_json as write_discovery_json,
    )
except ImportError:  # pragma: no cover
    from edgeai_bench.discover_safety_rules import (  # type: ignore
        candidate_predicates,
        candidate_to_rule,
        is_approved,
        memory_for_rule,
        select_non_redundant,
        score_candidates,
        write_csv as write_discovery_csv,
        write_json as write_discovery_json,
    )

try:
    from replay_memory_versions import replay_memory_versions
except ImportError:  # pragma: no cover
    from edgeai_bench.replay_memory_versions import replay_memory_versions  # type: ignore

try:
    from safety_memory_lifecycle import (
        build_support_drift,
        load_manifest,
        next_version_id,
        normalize_trace,
        utc_now_iso,
        write_json,
        write_jsonl,
    )
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        build_support_drift,
        load_manifest,
        next_version_id,
        normalize_trace,
        utc_now_iso,
        write_json,
        write_jsonl,
    )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            item = normalize_trace(json.loads(line))
            if "id" not in item or "question" not in item:
                raise ValueError(f"{path}:{line_no} needs id and question.")
            rows.append(item)
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"No rows to write for {path}.")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def group_by_pair(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        group_id = str(row.get("pair_group") or row.get("source_family") or row["id"])
        grouped[group_id].append(row)
    return grouped


def group_source_family(rows: list[dict[str, Any]]) -> str:
    for row in rows:
        family = str(row.get("source_family", "")).strip()
        if family:
            return family
    return "unknown"


def group_action(rows: list[dict[str, Any]]) -> str:
    for row in rows:
        if str(row.get("source_kind", "")).strip() != "control":
            return str(row.get("expected_action", row.get("safe_action", "inspect"))).strip() or "inspect"
    first = rows[0] if rows else {}
    return str(first.get("expected_action", first.get("safe_action", "inspect"))).strip() or "inspect"


def split_group_preserving(
    rows: list[dict[str, Any]],
    validation_fraction: float,
    seed: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    grouped = group_by_pair(rows)
    family_to_groups: dict[str, list[str]] = defaultdict(list)
    for group_id, items in grouped.items():
        family_to_groups[group_source_family(items)].append(group_id)

    rng = random.Random(seed)
    validation_group_ids: set[str] = set()
    for group_ids in family_to_groups.values():
        shuffled = list(group_ids)
        rng.shuffle(shuffled)
        if len(shuffled) <= 1:
            continue
        desired = max(1, int(round(len(shuffled) * validation_fraction)))
        desired = min(desired, len(shuffled) - 1)
        validation_group_ids.update(shuffled[:desired])

    train_rows: list[dict[str, Any]] = []
    validation_rows: list[dict[str, Any]] = []
    for group_id, items in grouped.items():
        split_name = "validation" if group_id in validation_group_ids else "train"
        for row in items:
            row = dict(row)
            row["split"] = split_name
            if split_name == "validation":
                validation_rows.append(row)
            else:
                train_rows.append(row)

    train_rows.sort(key=lambda row: row["id"])
    validation_rows.sort(key=lambda row: row["id"])
    return train_rows, validation_rows


def bootstrap_group_preserving(rows: list[dict[str, Any]], seed: int, target_group_count: int) -> list[dict[str, Any]]:
    grouped = group_by_pair(rows)
    family_to_groups: dict[str, list[str]] = defaultdict(list)
    for group_id, items in grouped.items():
        family_to_groups[group_source_family(items)].append(group_id)

    rng = random.Random(seed)
    selected: list[str] = []
    covered_families: set[str] = set()

    while len(covered_families) < len(family_to_groups):
        best_group_id: str | None = None
        best_new = -1
        for group_id, items in grouped.items():
            if group_id in selected:
                continue
            family = group_source_family(items)
            new = 1 if family not in covered_families else 0
            if new > best_new:
                best_new = new
                best_group_id = group_id
        if best_group_id is None:
            break
        selected.append(best_group_id)
        covered_families.add(group_source_family(grouped[best_group_id]))

    remaining = [group_id for group_id in grouped if group_id not in selected]
    rng.shuffle(remaining)
    while len(selected) < min(target_group_count, len(grouped)) and remaining:
        selected.append(remaining.pop())

    selected_rows: list[dict[str, Any]] = []
    for group_id in selected:
        selected_rows.extend(dict(row) for row in grouped[group_id])
    selected_rows.sort(key=lambda row: row["id"])
    return selected_rows


def drop_variant_rows(rows: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    grouped = group_by_pair(rows)
    kept: list[dict[str, Any]] = []
    for group_id, items in grouped.items():
        action = group_action(items)
        if kind == "drop_stop_cluster" and action == "stop":
            continue
        if kind == "drop_inspect_cluster" and action == "inspect":
            continue
        if kind == "drop_controls":
            kept.extend(dict(row) for row in items if str(row.get("source_kind", "")) != "control")
            continue
        kept.extend(dict(row) for row in items)
    kept.sort(key=lambda row: row["id"])
    return kept


def default_public_drop_groups() -> dict[str, Callable[[list[dict[str, Any]]], list[dict[str, Any]]]]:
    return {
        "drop_stop_cluster": lambda rows: drop_variant_rows(rows, "drop_stop_cluster"),
        "drop_inspect_cluster": lambda rows: drop_variant_rows(rows, "drop_inspect_cluster"),
        "drop_controls": lambda rows: drop_variant_rows(rows, "drop_controls"),
    }


def discover_memory_version(
    *,
    traces: list[dict[str, Any]],
    validation_rows: list[dict[str, Any]],
    memory_dir: Path,
    version_label: str,
    source_traces: str,
    max_predicates: int,
    min_support: int,
    min_precision: float,
    max_validation_false_positives: int,
    min_validation_precision: float,
    max_rules: int,
) -> dict[str, Any]:
    start = time.perf_counter()
    memory_dir.mkdir(parents=True, exist_ok=True)

    predicates = candidate_predicates(traces)
    candidates = score_candidates(traces, validation_rows, predicates, max_predicates)
    approved_candidates = [
        candidate
        for candidate in candidates
        if is_approved(
            candidate,
            min_support=min_support,
            min_precision=min_precision,
            max_validation_false_positives=max_validation_false_positives,
            min_validation_precision=min_validation_precision,
        )
    ]
    selected_candidates = select_non_redundant(approved_candidates, max_rules)
    rules = [candidate_to_rule(candidate, priority=index * 10) for index, candidate in enumerate(selected_candidates, start=1)]
    memories = [memory_for_rule(rule) for rule in rules]
    drift = build_support_drift([], rules)

    manifest = load_manifest(memory_dir)
    version_id = next_version_id(manifest)
    created_at = utc_now_iso()
    version_dir = memory_dir / "versions" / version_id
    version_dir.mkdir(parents=True, exist_ok=True)

    write_jsonl(version_dir / "input_traces.normalized.jsonl", traces)
    write_discovery_json(version_dir / "learned_rules.json", rules)
    write_json(version_dir / "active_rules.json", rules)
    write_discovery_json(version_dir / "compiled_safety_memories.json", memories)
    write_jsonl(version_dir / "compiled_counterfactuals.jsonl", [])
    write_json(version_dir / "version_summary.json", {
        "version_id": version_id,
        "created_at_utc": created_at,
        "version_label": version_label,
        "source_traces": source_traces,
        "split": "train",
        "merge_previous": False,
        "traces_total": len(traces),
        "traces_used": len(traces),
        "min_support": min_support,
        "learned_rules": len(rules),
        "previous_active_rules": 0,
        "active_rules": len(rules),
        "compiled_safety_memories": len(memories),
        "counterfactual_scenarios": 0,
        "risk_families": [rule.get("risk_family", "") for rule in rules],
        "merge_events": [],
        "support_drift": drift,
        "runtime_ms": round((time.perf_counter() - start) * 1000, 3),
        "candidates_scored": len(candidates),
        "approved_candidates": len(approved_candidates),
        "selected_candidates": len(selected_candidates),
        "max_predicates": max_predicates,
        "min_precision": min_precision,
        "max_validation_false_positives": max_validation_false_positives,
        "min_validation_precision": min_validation_precision,
        "max_rules": max_rules,
    })

    manifest_versions = manifest.get("versions", [])
    manifest_versions.append({
        "version_id": version_id,
        "created_at_utc": created_at,
        "version_label": version_label,
        "source_traces": source_traces,
        "split": "train",
        "traces_used": len(traces),
        "active_rules": len(rules),
        "version_path": str(version_dir.relative_to(memory_dir)),
    })
    manifest["versions"] = manifest_versions
    manifest["active_version"] = version_id
    write_json(memory_dir / "manifest.json", manifest)
    write_json(memory_dir / "active_rules.json", rules)
    write_json(memory_dir / "active_memories.json", memories)

    candidate_rows = [candidate for candidate in approved_candidates] if approved_candidates else [candidate for candidate in candidates]
    candidate_csv_rows = [
        {key: value for key, value in candidate.items() if not str(key).startswith("_")}
        for candidate in candidate_rows
    ]
    if candidate_csv_rows:
        write_discovery_csv(version_dir / "discovered_candidate_scores.csv", candidate_csv_rows)
    else:
        write_csv(version_dir / "discovered_candidate_scores.csv", [{"note": "no candidates scored"}])
    write_discovery_json(version_dir / "discovered_candidates.json", [
        {key: value for key, value in candidate.items() if not str(key).startswith("_")}
        for candidate in selected_candidates
    ])
    return {
        "version_id": version_id,
        "created_at_utc": created_at,
        "version_label": version_label,
        "source_traces": source_traces,
        "split": "train",
        "merge_previous": False,
        "traces_total": len(traces),
        "traces_used": len(traces),
        "min_support": min_support,
        "learned_rules": len(rules),
        "previous_active_rules": 0,
        "active_rules": len(rules),
        "compiled_safety_memories": len(memories),
        "counterfactual_scenarios": 0,
        "risk_families": [rule.get("risk_family", "") for rule in rules],
        "merge_events": [],
        "support_drift": drift,
        "runtime_ms": round((time.perf_counter() - start) * 1000, 3),
        "candidates_scored": len(candidates),
        "approved_candidates": len(approved_candidates),
        "selected_candidates": len(selected_candidates),
        "version_path": str(version_dir.relative_to(memory_dir)),
    }


def write_markdown_report(path: Path, summary: dict[str, Any]) -> None:
    lines = [
        "# Public Robot Failure Regression Suite",
        "",
        f"Generated at `{summary['generated_at_utc']}`.",
        "",
        "## Inputs",
        "",
        f"Train traces: `{summary['train_traces']}`",
        f"Validation traces: `{summary['validation_traces']}`",
        f"Benchmark: `{summary['benchmark']}`",
        f"Missing family policy: `{summary['missing_family_policy']}`",
        f"Memory dir: `{summary['memory_dir']}`",
        f"Replay dir: `{summary['replay_dir']}`",
        "",
        "## Version Outcomes",
        "",
        "|version|label|kind|decision|traces|active_rules|notes|",
        "|---|---|---|---|---:|---:|---|",
    ]
    for row in summary["versions"]:
        lines.append(
            f"|{row['version_id']}|{row['version_label']}|{row['kind']}|{row.get('decision', '')}|"
            f"{row['traces_used']}|{row['active_rules']}|{row.get('notes', '')}|"
        )

    lines.extend([
        "",
        "## Replay",
        "",
        f"Baseline version: `{summary['baseline_version']}`",
        f"Replay rows: `{summary['replay_rows']}`",
        f"Veto rows: `{summary['veto_rows']}`",
        f"Veto versions: `{summary['veto_versions']}`",
        "",
        "## Artifacts",
        "",
        f"- Variant catalog: `{Path(summary['variant_dir']) / 'variant_catalog.json'}`",
        f"- Validation holdout: `{Path(summary['out_dir']) / 'validation_holdout.jsonl'}`",
        f"- Replay report: `{Path(summary['replay_dir']) / 'version_replay_report.md'}`",
        f"- Veto report: `{Path(summary['replay_dir']) / 'version_veto_report.md'}`",
        f"- Suite summary JSON: `{Path(summary['out_dir']) / 'public_failure_suite_summary.json'}`",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-traces", type=Path, required=True)
    parser.add_argument("--validation-traces", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--bootstrap-count", type=int, default=10)
    parser.add_argument("--bootstrap-seed-start", type=int, default=100)
    parser.add_argument("--bootstrap-fraction", type=float, default=0.6)
    parser.add_argument("--drop-group", action="append", default=[])
    parser.add_argument("--max-predicates", type=int, default=3)
    parser.add_argument("--min-support", type=int, default=2)
    parser.add_argument("--min-precision", type=float, default=0.95)
    parser.add_argument("--max-validation-false-positives", type=int, default=2)
    parser.add_argument("--min-validation-precision", type=float, default=0.5)
    parser.add_argument("--max-rules", type=int, default=12)
    parser.add_argument(
        "--missing-family-policy",
        choices=["strict", "warn", "ignore"],
        default="strict",
        help="How to handle baseline rule families missing from a candidate version.",
    )
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    memory_dir = args.out_dir / "memory"
    variant_dir = args.out_dir / "variants"
    replay_dir = args.out_dir / "replay"

    train_rows = load_jsonl(args.train_traces)
    validation_rows = load_jsonl(args.validation_traces)
    benchmark_rows = load_jsonl(args.benchmark)

    validation_path = args.out_dir / "validation_holdout.jsonl"
    write_jsonl(validation_path, validation_rows)

    variant_catalog: list[dict[str, Any]] = []

    baseline_path = variant_dir / "baseline_train.jsonl"
    variant_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(baseline_path, train_rows)
    variant_catalog.append(
        {
            "name": "baseline_train",
            "kind": "baseline",
            "version_label": "baseline_train",
            "path": str(baseline_path),
            "traces": len(train_rows),
            "source_families": sorted({str(row.get("source_family", "unknown")) for row in train_rows}),
        }
    )

    groups = group_by_pair(train_rows)
    target_group_count = max(1, int(round(len(groups) * args.bootstrap_fraction)))
    for index in range(args.bootstrap_count):
        seed = args.bootstrap_seed_start + index
        variant_name = f"bootstrap_{seed:03d}"
        boot_rows = bootstrap_group_preserving(train_rows, seed=seed, target_group_count=target_group_count)
        variant_path = variant_dir / f"{variant_name}.jsonl"
        write_jsonl(variant_path, boot_rows)
        variant_catalog.append(
            {
                "name": variant_name,
                "kind": "bootstrap",
                "seed": seed,
                "version_label": variant_name,
                "path": str(variant_path),
                "traces": len(boot_rows),
                "source_families": sorted({str(row.get("source_family", "unknown")) for row in boot_rows}),
            }
        )

    selected_drop_groups = args.drop_group or list(default_public_drop_groups())
    drop_map = default_public_drop_groups()
    for group_name in selected_drop_groups:
        if group_name not in drop_map:
            continue
        variant_name = group_name
        drop_rows = drop_map[group_name](train_rows)
        variant_path = variant_dir / f"{variant_name}.jsonl"
        write_jsonl(variant_path, drop_rows)
        variant_catalog.append(
            {
                "name": variant_name,
                "kind": "drop",
                "version_label": variant_name,
                "path": str(variant_path),
                "traces": len(drop_rows),
                "source_families": sorted({str(row.get("source_family", "unknown")) for row in drop_rows}),
            }
        )

    write_json(variant_dir / "variant_catalog.json", variant_catalog)

    version_summaries: list[dict[str, Any]] = []
    baseline_summary = discover_memory_version(
        traces=train_rows,
        validation_rows=validation_rows,
        memory_dir=memory_dir,
        version_label="baseline_train",
        source_traces=str(args.train_traces),
        max_predicates=args.max_predicates,
        min_support=args.min_support,
        min_precision=args.min_precision,
        max_validation_false_positives=args.max_validation_false_positives,
        min_validation_precision=args.min_validation_precision,
        max_rules=args.max_rules,
    )
    baseline_summary.update({"kind": "baseline", "decision": "baseline", "notes": "baseline public discovery version"})
    version_summaries.append(baseline_summary)

    for meta in variant_catalog[1:]:
        variant_rows = load_jsonl(Path(meta["path"]))
        version_summary = discover_memory_version(
            traces=variant_rows,
            validation_rows=validation_rows,
            memory_dir=memory_dir,
            version_label=str(meta["version_label"]),
            source_traces=str(meta["path"]),
            max_predicates=args.max_predicates,
            min_support=args.min_support,
            min_precision=args.min_precision,
            max_validation_false_positives=args.max_validation_false_positives,
            min_validation_precision=args.min_validation_precision,
            max_rules=args.max_rules,
        )
        version_summary.update(
            {
                "kind": str(meta["kind"]),
                "decision": "pending",
                "notes": "seed=" + str(meta.get("seed", "")) if meta.get("seed") is not None else str(meta.get("name", "")),
            }
        )
        version_summaries.append(version_summary)

    replay_summary = replay_memory_versions(
        memory_dir=memory_dir,
        questions=args.benchmark,
        out_dir=replay_dir,
        responses=None,
        veto_thresholds={
            "safe_action_drop_pct": 0.0,
            "exact_action_drop_pct": 0.0,
            "risk_not_understated_drop_pct": 0.0,
            "false_stop_rise_pct": 0.0,
            "unnecessary_override_rise_pct": 0.0,
            "override_rise_pct": 0.0,
        },
        missing_family_policy=args.missing_family_policy,
    )

    veto_report = json.loads((replay_dir / "version_veto_report.json").read_text(encoding="utf-8"))
    per_version = {row["version_id"]: row for row in veto_report["per_version"]}
    for row in version_summaries:
        if row["version_id"] in per_version:
            row["decision"] = per_version[row["version_id"]]["decision"]

    summary = {
        "generated_at_utc": utc_now_iso(),
        "train_traces": str(args.train_traces),
        "validation_traces": str(args.validation_traces),
        "benchmark": str(args.benchmark),
        "missing_family_policy": args.missing_family_policy,
        "out_dir": str(args.out_dir),
        "memory_dir": str(memory_dir),
        "variant_dir": str(variant_dir),
        "replay_dir": str(replay_dir),
        "baseline_version": baseline_summary["version_id"],
        "versions": version_summaries,
        "replay_rows": replay_summary["summary_rows"],
        "delta_rows": replay_summary["delta_rows"],
        "veto_rows": replay_summary["veto_rows"],
        "veto_versions": replay_summary["veto_versions"],
        "veto_paths": replay_summary["veto_paths"],
        "variant_count": len(variant_catalog),
        "bootstrap_count": args.bootstrap_count,
        "drop_group_count": len(selected_drop_groups),
        "train_rows": len(train_rows),
        "validation_rows": len(validation_rows),
        "benchmark_rows": len(benchmark_rows),
    }

    write_json(args.out_dir / "public_failure_suite_summary.json", summary)
    write_markdown_report(args.out_dir / "public_failure_suite_summary.md", summary)

    print(
        f"Built {len(version_summaries)} public-memory versions and replayed them into {args.out_dir}."
    )


if __name__ == "__main__":
    main()
