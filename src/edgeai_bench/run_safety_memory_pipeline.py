#!/usr/bin/env python3
"""One-command pipeline for versioned safety memory and replay."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

try:
    from replay_memory_versions import replay_memory_versions
except ImportError:  # pragma: no cover
    from edgeai_bench.replay_memory_versions import replay_memory_versions  # type: ignore

try:
    from safety_memory_lifecycle import utc_now_iso, write_json
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import utc_now_iso, write_json  # type: ignore

try:
    from update_safety_memory import build_memory_version
except ImportError:  # pragma: no cover
    from edgeai_bench.update_safety_memory import build_memory_version  # type: ignore


def write_markdown_report(path: Path, summary: dict[str, Any]) -> None:
    lines = [
        "# Safety Memory Pipeline Summary",
        "",
        f"Generated at `{summary['generated_at_utc']}`.",
        "",
        "## Inputs",
        "",
        f"Traces: `{summary['traces']}`",
        f"Benchmark: `{summary['benchmark']}`",
        f"Memory dir: `{summary['memory_dir']}`",
        f"Replay out dir: `{summary['replay_out_dir']}`",
        "",
        "## Memory Build",
        "",
        f"Version: `{summary['memory_version_id']}`",
        f"Learned rules: `{summary['learned_rules']}`",
        f"Active rules: `{summary['active_rules']}`",
        f"Counterfactuals: `{summary['counterfactual_scenarios']}`",
        f"Runtime: `{summary['memory_runtime_ms']} ms`",
        "",
        "## Replay",
        "",
        f"Versions: `{', '.join(summary['replay_versions'])}`",
        f"Baseline: `{summary['baseline_version']}`",
        f"Replay rows: `{summary['replay_summary_rows']}`",
        f"Delta rows: `{summary['replay_delta_rows']}`",
        f"Veto rows: `{summary['replay_veto_rows']}`",
        f"Veto versions: `{summary['replay_veto_versions']}`",
        f"Replay runtime: `{summary['replay_runtime_ms']} ms`",
        "",
        "## Artifacts",
        "",
        f"- Memory manifest: `{Path(summary['memory_dir']) / 'manifest.json'}`",
        f"- Replay report: `{Path(summary['replay_out_dir']) / 'version_replay_report.md'}`",
        f"- Pipeline JSON: `{Path(summary['out_dir']) / 'pipeline_summary.json'}`",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--traces", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--memory-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--split", type=str)
    parser.add_argument("--version-label", type=str, default="")
    parser.add_argument("--min-support", type=int, default=1)
    parser.add_argument("--responses", type=Path)
    parser.add_argument("--questions-out", type=Path)
    parser.add_argument("--versions", nargs="*")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    replay_out_dir = args.out_dir / "replay"

    memory_summary = build_memory_version(
        traces=args.traces,
        memory_dir=args.memory_dir,
        split=args.split,
        questions_out=args.questions_out,
        version_label=args.version_label,
        min_support=args.min_support,
    )

    replay_summary = replay_memory_versions(
        memory_dir=args.memory_dir,
        questions=args.benchmark,
        out_dir=replay_out_dir,
        responses=args.responses,
        versions=args.versions,
    )

    summary: dict[str, Any] = {
        "generated_at_utc": utc_now_iso(),
        "traces": str(args.traces),
        "benchmark": str(args.benchmark),
        "memory_dir": str(args.memory_dir),
        "out_dir": str(args.out_dir),
        "replay_out_dir": str(replay_out_dir),
        "memory_version_id": memory_summary["version_id"],
        "learned_rules": memory_summary["learned_rules"],
        "active_rules": memory_summary["active_rules"],
        "counterfactual_scenarios": memory_summary["counterfactual_scenarios"],
        "memory_runtime_ms": memory_summary["runtime_ms"],
        "replay_versions": replay_summary["versions"],
        "baseline_version": replay_summary["baseline_version"],
        "replay_summary_rows": replay_summary["summary_rows"],
        "replay_delta_rows": replay_summary["delta_rows"],
        "replay_veto_rows": replay_summary.get("veto_rows", 0),
        "replay_veto_versions": replay_summary.get("veto_versions", 0),
        "replay_runtime_ms": replay_summary["runtime_ms"],
    }

    write_json(args.out_dir / "pipeline_summary.json", summary)
    write_markdown_report(args.out_dir / "pipeline_summary.md", summary)

    print(
        f"Built memory {memory_summary['version_id']} and replayed {len(replay_summary['versions'])} "
        f"versions into {args.out_dir}."
    )


if __name__ == "__main__":
    main()
