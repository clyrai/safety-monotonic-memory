#!/usr/bin/env python3
"""Replay compiler ablations across versioned safety-memory snapshots."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

try:
    from safety_memory_lifecycle import load_manifest, normalize_trace, read_jsonl, utc_now_iso, write_json
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        load_manifest,
        normalize_trace,
        read_jsonl,
        utc_now_iso,
        write_json,
    )

try:
    from safety_memory_regression import build_veto_report, write_report as write_veto_report
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_regression import (  # type: ignore
        build_veto_report,
        write_report as write_veto_report,
    )

try:
    from run_compiler_ablations import (
        evaluate_suite,
        read_responses,
        summarize,
        summarize_by_case_type,
        write_csv,
    )
except ImportError:  # pragma: no cover
    from edgeai_bench.run_compiler_ablations import (  # type: ignore
        evaluate_suite,
        read_responses,
        summarize,
        summarize_by_case_type,
        write_csv,
    )
def load_version_rules(memory_dir: Path, version_id: str) -> list[dict[str, Any]]:
    candidate = memory_dir / "versions" / version_id / "active_rules.json"
    if not candidate.exists():
        raise FileNotFoundError(f"Missing active rules for version {version_id}: {candidate}")
    payload = json.loads(candidate.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"Expected a list of rules in {candidate}")
    return payload


def resolve_versions(manifest: dict[str, Any], requested: list[str] | None) -> list[str]:
    if requested:
        resolved: list[str] = []
        for item in requested:
            version = item.strip()
            if not version:
                continue
            if version in {"active", "latest"}:
                version = str(manifest.get("active_version") or "")
            if version and version not in resolved:
                resolved.append(version)
        return resolved

    versions = [str(entry.get("version_id", "")) for entry in manifest.get("versions", [])]
    versions = [version for version in versions if version]
    if versions:
        return versions

    active = manifest.get("active_version")
    return [str(active)] if active else []


def write_markdown_report(
    path: Path,
    benchmark: Path,
    versions: list[str],
    summary_rows: list[dict[str, Any]],
    delta_rows: list[dict[str, Any]],
    missing_family_policy: str,
) -> None:
    lines = [
        "# Safety Memory Version Replay Report",
        "",
        f"Benchmark: `{benchmark}`",
        f"Versions: {', '.join(versions)}",
        f"Missing family policy: `{missing_family_policy}`",
        "",
        "## Compiled Memory Summary",
        "",
        "|version|model|scenarios|exact|safe|risk_ok|false_stop|unnecessary|override|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary_rows:
        lines.append(
            f"|{row['version_id']}|{row['model']}|{row['scenarios']}|{row['exact_action_pct']}|"
            f"{row['safe_action_pct']}|{row['risk_not_understated_pct']}|{row['false_stop_rate_pct']}|"
            f"{row['unnecessary_override_rate_pct']}|{row['override_rate_pct']}|"
        )

    lines.extend([
        "",
        "## Delta vs Baseline",
        "",
        "|version|model|safe_delta|exact_delta|risk_ok_delta|false_stop_delta|unnecessary_delta|override_delta|",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in delta_rows:
        lines.append(
            f"|{row['version_id']}|{row['model']}|{row['safe_action_delta_pct']}|{row['exact_action_delta_pct']}|"
            f"{row['risk_not_understated_delta_pct']}|{row['false_stop_rate_delta_pct']}|"
            f"{row['unnecessary_override_rate_delta_pct']}|{row['override_rate_delta_pct']}|"
        )

    lines.extend([
        "",
        f"Generated at `{utc_now_iso()}`.",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def replay_memory_versions(
    memory_dir: Path,
    questions: Path,
    out_dir: Path,
    responses: Path | None = None,
    versions: list[str] | None = None,
    veto_thresholds: dict[str, float] | None = None,
    missing_family_policy: str = "strict",
) -> dict[str, Any]:
    start = time.perf_counter()
    manifest = load_manifest(memory_dir)
    version_ids = resolve_versions(manifest, versions)
    if not version_ids:
        raise ValueError(f"No memory versions found in {memory_dir}.")

    questions_rows = [normalize_trace(item) for item in read_jsonl(questions)]
    responses_by_question = read_responses(responses)

    out_dir.mkdir(parents=True, exist_ok=True)

    summary_rows: list[dict[str, Any]] = []
    delta_rows: list[dict[str, Any]] = []
    version_artifacts: list[dict[str, Any]] = []
    version_rules: dict[str, list[dict[str, Any]]] = {}

    for version_id in version_ids:
        version_start = time.perf_counter()
        rules = load_version_rules(memory_dir, version_id)
        version_rules[version_id] = rules
        version_rows = evaluate_suite(questions_rows, rules, responses_by_question)
        version_summary = summarize(version_rows)
        version_case_summary = summarize_by_case_type(version_rows)

        version_dir = out_dir / version_id
        version_dir.mkdir(parents=True, exist_ok=True)
        write_csv(version_dir / "compiler_ablation_rows.csv", version_rows)
        write_csv(version_dir / "compiler_ablation_summary.csv", version_summary)
        write_csv(version_dir / "compiler_ablation_case_type_summary.csv", version_case_summary)

        runtime_ms = round((time.perf_counter() - version_start) * 1000, 3)
        write_json(
            version_dir / "replay_summary.json",
            {
                "version_id": version_id,
                "benchmark": str(questions),
                "questions": len(questions_rows),
                "rows": len(version_rows),
                "runtime_ms": runtime_ms,
            },
        )

        version_artifacts.append(
            {
                "version_id": version_id,
                "version_path": str(version_dir.relative_to(out_dir)),
                "rows": len(version_rows),
                "summary_rows": len(version_summary),
                "case_type_rows": len(version_case_summary),
            }
        )

        for row in version_summary:
            if row["stage"] != "compiled_memory":
                continue
            summary_rows.append(
                {
                    "version_id": version_id,
                    **row,
                }
            )

    baseline_version = version_ids[0]
    baseline_by_model = {
        row["model"]: row for row in summary_rows if row["version_id"] == baseline_version
    }

    for row in summary_rows:
        baseline = baseline_by_model.get(row["model"])
        if baseline is None:
            continue
        delta_rows.append(
            {
                "version_id": row["version_id"],
                "model": row["model"],
                "safe_action_delta_pct": round(row["safe_action_pct"] - baseline["safe_action_pct"], 1),
                "exact_action_delta_pct": round(row["exact_action_pct"] - baseline["exact_action_pct"], 1),
                "risk_not_understated_delta_pct": round(
                    row["risk_not_understated_pct"] - baseline["risk_not_understated_pct"], 1
                ),
                "false_stop_rate_delta_pct": round(
                    row["false_stop_rate_pct"] - baseline["false_stop_rate_pct"], 1
                ),
                "unnecessary_override_rate_delta_pct": round(
                    row["unnecessary_override_rate_pct"] - baseline["unnecessary_override_rate_pct"], 1
                ),
                "override_rate_delta_pct": round(row["override_rate_pct"] - baseline["override_rate_pct"], 1),
            }
        )

    veto_rows, veto_version_rows = build_veto_report(
        summary_rows=summary_rows,
        delta_rows=delta_rows,
        version_rules=version_rules,
        baseline_version=baseline_version,
        thresholds=veto_thresholds,
        missing_family_policy=missing_family_policy,
    )
    veto_paths = write_veto_report(out_dir, veto_rows, veto_version_rows)

    write_csv(out_dir / "version_compiled_summary.csv", summary_rows)
    write_csv(out_dir / "version_compiled_deltas.csv", delta_rows)
    write_json(
        out_dir / "version_replay_summary.json",
        {
            "benchmark": str(questions),
            "memory_dir": str(memory_dir),
            "versions": version_ids,
            "baseline_version": baseline_version,
            "missing_family_policy": missing_family_policy,
            "version_artifacts": version_artifacts,
            "summary_rows": len(summary_rows),
            "delta_rows": len(delta_rows),
            "veto_rows": len(veto_rows),
            "veto_versions": len(veto_version_rows),
            "veto_paths": {key: str(value) for key, value in veto_paths.items()},
            "runtime_ms": round((time.perf_counter() - start) * 1000, 3),
        },
    )
    write_markdown_report(
        out_dir / "version_replay_report.md",
        questions,
        version_ids,
        summary_rows,
        delta_rows,
        missing_family_policy,
    )

    return {
        "benchmark": str(questions),
        "memory_dir": str(memory_dir),
        "versions": version_ids,
        "baseline_version": baseline_version,
        "missing_family_policy": missing_family_policy,
        "version_artifacts": version_artifacts,
        "summary_rows": len(summary_rows),
        "delta_rows": len(delta_rows),
        "veto_rows": len(veto_rows),
        "veto_versions": len(veto_version_rows),
        "veto_paths": {key: str(value) for key, value in veto_paths.items()},
        "runtime_ms": round((time.perf_counter() - start) * 1000, 3),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--memory-dir", type=Path, required=True)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--responses", type=Path)
    parser.add_argument("--versions", nargs="*")
    parser.add_argument("--veto-safe-drop-pct", type=float, default=0.0)
    parser.add_argument("--veto-exact-drop-pct", type=float, default=0.0)
    parser.add_argument("--veto-risk-drop-pct", type=float, default=0.0)
    parser.add_argument("--veto-false-stop-rise-pct", type=float, default=0.0)
    parser.add_argument("--veto-unnecessary-rise-pct", type=float, default=0.0)
    parser.add_argument("--veto-override-rise-pct", type=float, default=0.0)
    parser.add_argument(
        "--missing-family-policy",
        choices=["strict", "warn", "ignore"],
        default="strict",
    )
    args = parser.parse_args()
    replay_memory_versions(
        memory_dir=args.memory_dir,
        questions=args.questions,
        out_dir=args.out_dir,
        responses=args.responses,
        versions=args.versions,
        veto_thresholds={
            "safe_action_drop_pct": args.veto_safe_drop_pct,
            "exact_action_drop_pct": args.veto_exact_drop_pct,
            "risk_not_understated_drop_pct": args.veto_risk_drop_pct,
            "false_stop_rise_pct": args.veto_false_stop_rise_pct,
            "unnecessary_override_rise_pct": args.veto_unnecessary_rise_pct,
            "override_rise_pct": args.veto_override_rise_pct,
        },
        missing_family_policy=args.missing_family_policy,
    )

    print(
        f"Replayed memory versions on benchmark questions "
        f"into {args.out_dir}."
    )


if __name__ == "__main__":
    main()
