#!/usr/bin/env python3
"""Run a single-shot static safety-memory evaluation.

This is the comparison point for versioned replay: it scores one rules source
on one benchmark without any replay history or regression gate.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

try:
    from run_compiler_ablations import (
        evaluate_suite,
        load_rules_source,
        read_jsonl,
        read_responses,
        summarize,
        summarize_by_case_type,
        write_csv,
    )
except ImportError:  # pragma: no cover
    from edgeai_bench.run_compiler_ablations import (  # type: ignore
        evaluate_suite,
        load_rules_source,
        read_jsonl,
        read_responses,
        summarize,
        summarize_by_case_type,
        write_csv,
    )

try:
    from safety_memory_lifecycle import utc_now_iso
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import utc_now_iso  # type: ignore


def write_markdown_report(path: Path, summary: dict[str, Any]) -> None:
    lines = [
        "# Static Safety Memory Baseline",
        "",
        f"Generated at `{summary['generated_at_utc']}`.",
        "",
        "## Inputs",
        "",
        f"Questions: `{summary['questions']}`",
        f"Responses: `{summary.get('responses', '')}`",
        f"Rules source: `{summary['rules_source_path']}`",
        f"Rules mode: `{summary['rules_mode']}`",
        "",
        "## Summary",
        "",
        f"Rows: `{summary['rows']}`",
        f"Runtime: `{summary['runtime_ms']} ms`",
        "",
        "## Artifacts",
        "",
        f"- Rows CSV: `{Path(summary['out_dir']) / 'compiler_ablation_rows.csv'}`",
        f"- Summary CSV: `{Path(summary['out_dir']) / 'compiler_ablation_summary.csv'}`",
        f"- Case Summary CSV: `{Path(summary['out_dir']) / 'compiler_ablation_case_type_summary.csv'}`",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--rules", type=Path)
    parser.add_argument("--memory-dir", type=Path)
    parser.add_argument("--memory-version", type=str)
    parser.add_argument("--responses", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    start = time.perf_counter()
    questions = read_jsonl(args.questions)
    rules, rules_meta = load_rules_source(args.rules, args.memory_dir, args.memory_version)
    responses = read_responses(args.responses)
    rows = evaluate_suite(questions, rules, responses)

    summary = summarize(rows)
    case_type_summary = summarize_by_case_type(rows)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.out_dir / "compiler_ablation_rows.csv", rows)
    write_csv(args.out_dir / "compiler_ablation_summary.csv", summary)
    write_csv(args.out_dir / "compiler_ablation_case_type_summary.csv", case_type_summary)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 3)
    payload = {
        "questions": len(questions),
        "rules": len(rules),
        "rows": len(rows),
        "runtime_ms": elapsed_ms,
        "responses_mode": "ollama" if args.responses else "simulated_smoke",
        "responses": str(args.responses) if args.responses else "",
        **rules_meta,
    }
    (args.out_dir / "static_baseline_summary.json").write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )
    write_markdown_report(args.out_dir / "static_baseline_summary.md", {
        **payload,
        "generated_at_utc": utc_now_iso(),
        "out_dir": str(args.out_dir),
    })

    print(f"Wrote static baseline outputs to {args.out_dir} in {elapsed_ms} ms.")


if __name__ == "__main__":
    main()
