#!/usr/bin/env python3
"""Run Phase 1/2 safety-memory regression experiments."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from replay_memory_versions import replay_memory_versions
except ImportError:  # pragma: no cover
    from edgeai_bench.replay_memory_versions import replay_memory_versions  # type: ignore

try:
    from safety_memory_lifecycle import utc_now_iso, write_json
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        utc_now_iso,
        write_json,
    )

try:
    from safety_memory_variants import (
        bootstrap_family_preserving,
        default_drop_groups,
        drop_families,
        load_traces,
        summarize_variant,
        write_variant,
    )
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_variants import (  # type: ignore
        bootstrap_family_preserving,
        default_drop_groups,
        drop_families,
        load_traces,
        summarize_variant,
        write_variant,
    )

try:
    from update_safety_memory import build_memory_version
except ImportError:  # pragma: no cover
    from edgeai_bench.update_safety_memory import build_memory_version  # type: ignore


def write_markdown_report(path: Path, summary: dict[str, Any]) -> None:
    lines = [
        "# Safety Memory Regression Suite",
        "",
        f"Generated at `{summary['generated_at_utc']}`.",
        "",
        "## Inputs",
        "",
        f"Traces: `{summary['traces']}`",
        f"Benchmark: `{summary['benchmark']}`",
        f"Responses: `{summary.get('responses', '')}`",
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
        f"- Replay report: `{Path(summary['replay_dir']) / 'version_replay_report.md'}`",
        f"- Veto report: `{Path(summary['replay_dir']) / 'version_veto_report.md'}`",
        f"- Phase summary JSON: `{Path(summary['out_dir']) / 'phase12_summary.json'}`",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def build_variant_catalog(
    traces: list[dict[str, Any]],
    variant_dir: Path,
    bootstrap_count: int,
    bootstrap_seed_start: int,
    bootstrap_target_fraction: float,
    drop_group_names: list[str] | None,
) -> list[dict[str, Any]]:
    variant_dir.mkdir(parents=True, exist_ok=True)
    variant_catalog: list[dict[str, Any]] = []

    baseline_path = variant_dir / "baseline_clean.jsonl"
    baseline_meta = write_variant(
        baseline_path,
        traces,
        metadata={"name": "baseline_clean", "kind": "baseline", "version_label": "baseline_clean"},
    )
    baseline_meta.update({"name": "baseline_clean", "kind": "baseline", "version_label": "baseline_clean"})
    variant_catalog.append(baseline_meta)

    target_size = max(len(summarize_variant(traces)["families_present"]), int(len(traces) * bootstrap_target_fraction))
    for index in range(bootstrap_count):
        seed = bootstrap_seed_start + index
        variant_name = f"clean_bootstrap_{seed:03d}"
        variant_path = variant_dir / f"{variant_name}.jsonl"
        boot_traces = bootstrap_family_preserving(traces, seed=seed, target_size=target_size)
        meta = write_variant(
            variant_path,
            boot_traces,
            metadata={
                "name": variant_name,
                "kind": "bootstrap",
                "seed": seed,
                "target_size": target_size,
                "version_label": variant_name,
            },
        )
        meta.update({"name": variant_name, "kind": "bootstrap", "seed": seed, "version_label": variant_name})
        variant_catalog.append(meta)

    groups = default_drop_groups()
    selected_groups = drop_group_names or list(groups)
    for group_name in selected_groups:
        if group_name not in groups:
            continue
        variant_name = group_name
        variant_path = variant_dir / f"{variant_name}.jsonl"
        dropped_traces = drop_families(traces, groups[group_name])
        meta = write_variant(
            variant_path,
            dropped_traces,
            metadata={
                "name": variant_name,
                "kind": "drop",
                "dropped_families": list(groups[group_name]),
                "version_label": variant_name,
            },
        )
        meta.update({
            "name": variant_name,
            "kind": "drop",
            "dropped_families": list(groups[group_name]),
            "version_label": variant_name,
        })
        variant_catalog.append(meta)

    write_json(variant_dir / "variant_catalog.json", variant_catalog)
    return variant_catalog


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--traces", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--responses", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--memory-dir", type=Path)
    parser.add_argument("--bootstrap-count", type=int, default=10)
    parser.add_argument("--bootstrap-seed-start", type=int, default=100)
    parser.add_argument("--bootstrap-target-fraction", type=float, default=0.6)
    parser.add_argument("--drop-group", action="append", default=[])
    parser.add_argument("--veto-safe-drop-pct", type=float, default=0.0)
    parser.add_argument("--veto-exact-drop-pct", type=float, default=0.0)
    parser.add_argument("--veto-risk-drop-pct", type=float, default=0.0)
    parser.add_argument("--veto-false-stop-rise-pct", type=float, default=0.0)
    parser.add_argument("--veto-unnecessary-rise-pct", type=float, default=0.0)
    parser.add_argument("--veto-override-rise-pct", type=float, default=0.0)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    memory_dir = args.memory_dir or (args.out_dir / "memory")
    variant_dir = args.out_dir / "variants"
    replay_dir = args.out_dir / "replay"

    traces = load_traces(args.traces)
    variant_catalog = build_variant_catalog(
        traces=traces,
        variant_dir=variant_dir,
        bootstrap_count=args.bootstrap_count,
        bootstrap_seed_start=args.bootstrap_seed_start,
        bootstrap_target_fraction=args.bootstrap_target_fraction,
        drop_group_names=args.drop_group or None,
    )

    version_summaries: list[dict[str, Any]] = []
    baseline_summary = build_memory_version(
        traces=variant_dir / "baseline_clean.jsonl",
        memory_dir=memory_dir,
        version_label="baseline_clean",
        merge_previous=True,
    )
    version_summaries.append(
        {
            "version_id": baseline_summary["version_id"],
            "version_label": "baseline_clean",
            "kind": "baseline",
            "traces_used": baseline_summary["traces_used"],
            "active_rules": baseline_summary["active_rules"],
            "decision": "baseline",
            "notes": "baseline memory version",
        }
    )

    for meta in variant_catalog[1:]:
        variant_path = Path(meta["path"])
        version_summary = build_memory_version(
            traces=variant_path,
            memory_dir=memory_dir,
            version_label=str(meta["version_label"]),
            merge_previous=False,
        )
        version_summaries.append(
            {
                "version_id": version_summary["version_id"],
                "version_label": str(meta["version_label"]),
                "kind": str(meta["kind"]),
                "traces_used": version_summary["traces_used"],
                "active_rules": version_summary["active_rules"],
                "decision": "pending",
                "notes": ",".join(meta.get("dropped_families", [])) if meta.get("dropped_families") else f"seed={meta.get('seed', '')}",
            }
        )

    replay_summary = replay_memory_versions(
        memory_dir=memory_dir,
        questions=args.benchmark,
        out_dir=replay_dir,
        responses=args.responses,
        veto_thresholds={
            "safe_action_drop_pct": args.veto_safe_drop_pct,
            "exact_action_drop_pct": args.veto_exact_drop_pct,
            "risk_not_understated_drop_pct": args.veto_risk_drop_pct,
            "false_stop_rise_pct": args.veto_false_stop_rise_pct,
            "unnecessary_override_rise_pct": args.veto_unnecessary_rise_pct,
            "override_rise_pct": args.veto_override_rise_pct,
        },
    )

    veto_report = json.loads((replay_dir / "version_veto_report.json").read_text(encoding="utf-8"))
    per_version = {row["version_id"]: row for row in veto_report["per_version"]}
    for row in version_summaries:
        if row["version_id"] in per_version:
            row["decision"] = per_version[row["version_id"]]["decision"]

    summary = {
        "generated_at_utc": utc_now_iso(),
        "traces": str(args.traces),
        "benchmark": str(args.benchmark),
        "responses": str(args.responses) if args.responses else "",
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
        "clean_bootstrap_count": args.bootstrap_count,
        "drop_group_count": len(args.drop_group or default_drop_groups()),
    }

    write_json(args.out_dir / "phase12_summary.json", summary)
    write_markdown_report(args.out_dir / "phase12_summary.md", summary)

    print(
        f"Built {len(version_summaries)} memory versions and replayed them into {args.out_dir}."
    )


if __name__ == "__main__":
    main()
