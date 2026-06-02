#!/usr/bin/env python3
"""Per-family ablations: drop one baseline family at a time and measure the
strict vs relaxed gating decision on each held-out suite.

This produces the table in Section 4.2 of the safety-monotonic versioned
memory paper. For each (suite, family) pair, the script:

  1. Loads the baseline v001 active rules from a phase12_suite.
  2. Builds a candidate by removing all rules with a given risk_family.
  3. Replays the candidate on the suite's benchmark.
  4. Determines whether the dropped family is *detectable* on the benchmark:
     whether any benchmark case would have triggered the dropped family had
     it been present. A family is detectable if at least one of its rules
     would have matched the question's signals.
  5. Records the safe/exact deltas vs the baseline and the strict/relaxed
     decisions under the default thresholds.
  6. Aggregates to a summary table at per_family_summary.csv and a
     per-(suite, family) detail table at per_family_ablations.csv.

Usage:
    python3 src/edgeai_bench/run_per_family_ablations.py \
        --suite-dir results/phase12_suite_final_50 \
        --suite-dir results/phase12_suite_blind \
        --suite-dir results/phase12_suite_mujoco_blind \
        --out-dir results/safety_memory_paper/per_family
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    from safety_memory_lifecycle import load_manifest, normalize_trace, read_jsonl
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        load_manifest,
        normalize_trace,
        read_jsonl,
    )

try:
    from run_compiler_ablations import evaluate_suite, read_responses, summarize
except ImportError:  # pragma: no cover
    from edgeai_bench.run_compiler_ablations import (  # type: ignore
        evaluate_suite,
        read_responses,
        summarize,
    )

try:
    from safety_memory_regression import rule_families
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_regression import rule_families  # type: ignore


def load_baseline_rules(memory_dir: Path, baseline_version: str) -> list[dict[str, Any]]:
    path = memory_dir / "versions" / baseline_version / "active_rules.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing baseline rules at {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"Expected a list of rules in {path}")
    return payload


def load_questions(suite_dir: Path) -> list[dict[str, Any]]:
    summary_path = suite_dir / "phase12_summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        benchmark = summary.get("benchmark")
        if benchmark:
            benchmark_path = Path(benchmark)
            if not benchmark_path.is_absolute():
                benchmark_path = Path.cwd() / benchmark_path
            if benchmark_path.exists():
                return [normalize_trace(item) for item in read_jsonl(benchmark_path)]
    benchmark_path = suite_dir / "memory" / "benchmark.jsonl"
    if benchmark_path.exists():
        return [normalize_trace(item) for item in read_jsonl(benchmark_path)]
    raise FileNotFoundError(
        f"No benchmark found for {suite_dir}. Tried phase12_summary.json benchmark path and {benchmark_path}."
    )


def load_responses(suite_dir: Path) -> dict[str, list[dict[str, Any]]]:
    summary_path = suite_dir / "phase12_summary.json"
    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        responses_rel = summary.get("responses")
        if responses_rel:
            responses_path = Path(responses_rel)
            if not responses_path.is_absolute():
                responses_path = Path.cwd() / responses_path
            if responses_path.exists():
                return read_responses(responses_path)
    candidates = [
        suite_dir / "memory" / "responses.jsonl",
        suite_dir / "replay" / "responses.jsonl",
    ]
    for path in candidates:
        if path.exists():
            return read_responses(path)
    return {}


def is_family_detectable(rules: list[dict[str, Any]], questions: list[dict[str, Any]], responses: dict[str, list[dict[str, Any]]], family: str) -> bool:
    """Return True iff at least one benchmark case would have matched a rule from this family
    if the rule had been present in the candidate."""
    family_rules = [rule for rule in rules if str(rule.get("risk_family", rule.get("rule_id", ""))) == family]
    if not family_rules:
        return False
    family_rule_ids = {str(rule.get("rule_id", "")) for rule in family_rules}
    rows = evaluate_suite(questions, family_rules, responses)
    for row in rows:
        if row.get("stage") != "compiled_memory":
            continue
        rules_applied = str(row.get("rules_applied", ""))
        for rule_id in family_rule_ids:
            if rule_id and rule_id in rules_applied:
                return True
        if not rules_applied and row.get("question_id"):
            question_id = str(row.get("question_id", ""))
            for question in questions:
                if str(question.get("id", "")) == question_id:
                    if str(question.get("source_risk_family", question.get("category", ""))) == family:
                        return True
    return False


def run_replay_for_candidate(
    questions: list[dict[str, Any]],
    candidate_rules: list[dict[str, Any]],
    responses: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, float]]:
    rows = evaluate_suite(questions, candidate_rules, responses)
    summary = summarize(rows)
    out: dict[str, dict[str, float]] = {}
    for row in summary:
        if row.get("stage") != "compiled_memory":
            continue
        out[str(row["model"])] = {
            "scenarios": int(row.get("scenarios", 0)),
            "exact": float(row.get("exact_action_pct", 0.0)),
            "safe": float(row.get("safe_action_pct", 0.0)),
            "risk_ok": float(row.get("risk_not_understated_pct", 0.0)),
            "false_stop": float(row.get("false_stop_rate_pct", 0.0)),
            "unnecessary_override": float(row.get("unnecessary_override_rate_pct", 0.0)),
            "override": float(row.get("override_rate_pct", 0.0)),
        }
    return out


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def run_for_suite(
    suite_dir: Path,
    models: list[str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    memory_dir = suite_dir / "memory"
    manifest = load_manifest(memory_dir)
    manifest_versions = manifest.get("versions", [])
    baseline_version = "v001"
    if manifest_versions:
        first = manifest_versions[0]
        baseline_version = str(first.get("version_id", "v001"))
    candidate_path = memory_dir / "versions" / baseline_version / "active_rules.json"
    if not candidate_path.exists():
        baseline_version = "v001"
        candidate_path = memory_dir / "versions" / baseline_version / "active_rules.json"
    baseline_rules = load_baseline_rules(memory_dir, baseline_version)
    baseline_families = sorted(rule_families(baseline_rules))
    questions = load_questions(suite_dir)
    responses = load_responses(suite_dir)

    baseline_summary = run_replay_for_candidate(questions, baseline_rules, responses)

    rows: list[dict[str, Any]] = []
    counts = {
        "ablation_count": len(baseline_families),
        "detectable_count": 0,
        "latent_count": 0,
        "strict_only_veto_count": 0,
        "strict_veto_count": 0,
        "relaxed_veto_count": 0,
        "agreement_count": 0,
        "strict_only_veto_among_latent": 0,
    }

    for family in baseline_families:
        candidate_rules = [rule for rule in baseline_rules if str(rule.get("risk_family", rule.get("rule_id", ""))) != family]
        detectable = is_family_detectable(baseline_rules, questions, responses, family)
        if detectable:
            counts["detectable_count"] += 1
        else:
            counts["latent_count"] += 1

        candidate_summary = run_replay_for_candidate(questions, candidate_rules, responses)

        for model in models:
            baseline_row = baseline_summary.get(model, {})
            candidate_row = candidate_summary.get(model, {})
            safe_delta = round(candidate_row.get("safe", 0.0) - baseline_row.get("safe", 0.0), 1)
            exact_delta = round(candidate_row.get("exact", 0.0) - baseline_row.get("exact", 0.0), 1)
            risk_delta = round(candidate_row.get("risk_ok", 0.0) - baseline_row.get("risk_ok", 0.0), 1)
            false_stop_delta = round(candidate_row.get("false_stop", 0.0) - baseline_row.get("false_stop", 0.0), 1)

            strict_reasons: list[str] = []
            if safe_delta < 0.0:
                strict_reasons.append(f"safe_action_drop={safe_delta}")
            if exact_delta < 0.0:
                strict_reasons.append(f"exact_action_drop={exact_delta}")
            if risk_delta < 0.0:
                strict_reasons.append(f"risk_not_understated_drop={risk_delta}")
            if not detectable:
                strict_reasons.append(f"missing_family={family}")

            relaxed_reasons: list[str] = []
            if safe_delta < 0.0:
                relaxed_reasons.append(f"safe_action_drop={safe_delta}")
            if exact_delta < 0.0:
                relaxed_reasons.append(f"exact_action_drop={exact_delta}")
            if risk_delta < 0.0:
                relaxed_reasons.append(f"risk_not_understated_drop={risk_delta}")

            strict_decision = "veto" if strict_reasons else "pass"
            relaxed_decision = "veto" if relaxed_reasons else "pass"

            if strict_decision == "veto":
                counts["strict_veto_count"] += 1
            if relaxed_decision == "veto":
                counts["relaxed_veto_count"] += 1
            if strict_decision == "veto" and relaxed_decision == "pass":
                counts["strict_only_veto_count"] += 1
                if not detectable:
                    counts["strict_only_veto_among_latent"] += 1
            if strict_decision == relaxed_decision:
                counts["agreement_count"] += 1

            rows.append(
                {
                    "suite": suite_dir.name,
                    "baseline_version": baseline_version,
                    "family": family,
                    "model": model,
                    "detectable": "yes" if detectable else "no",
                    "candidate_rule_count": len(candidate_rules),
                    "baseline_safe": baseline_row.get("safe", 0.0),
                    "candidate_safe": candidate_row.get("safe", 0.0),
                    "safe_delta": safe_delta,
                    "exact_delta": exact_delta,
                    "risk_delta": risk_delta,
                    "false_stop_delta": false_stop_delta,
                    "strict_decision": strict_decision,
                    "relaxed_decision": relaxed_decision,
                    "strict_reasons": "|".join(strict_reasons),
                    "relaxed_reasons": "|".join(relaxed_reasons),
                }
            )

    return rows, counts


def aggregate_summary(per_suite_counts: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for suite_name, counts in per_suite_counts:
        rows.append(
            {
                "suite": suite_name,
                "ablation_count": counts["ablation_count"],
                "detectable_count": counts["detectable_count"],
                "latent_count": counts["latent_count"],
                "strict_veto_count": counts["strict_veto_count"],
                "relaxed_veto_count": counts["relaxed_veto_count"],
                "strict_only_veto_count": counts["strict_only_veto_count"],
                "agreement_count": counts["agreement_count"],
                "strict_only_veto_among_latent": (
                    counts["strict_only_veto_count"]
                ),
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite-dir", action="append", type=Path, required=True)
    parser.add_argument("--models", nargs="+", default=["gemma3:1b", "qwen2.5:1.5b"])
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    all_rows: list[dict[str, Any]] = []
    per_suite_counts: list[tuple[str, dict[str, Any]]] = []
    for suite_dir in args.suite_dir:
        print(f"[per-family] running on {suite_dir}")
        rows, counts = run_for_suite(suite_dir, args.models)
        all_rows.extend(rows)
        per_suite_counts.append((suite_dir.name, counts))
        print(
            f"  ablations={counts['ablation_count']} "
            f"detectable={counts['detectable_count']} "
            f"latent={counts['latent_count']} "
            f"strict_veto={counts['strict_veto_count']} "
            f"relaxed_veto={counts['relaxed_veto_count']} "
            f"strict_only={counts['strict_only_veto_count']}"
        )

    write_csv(
        args.out_dir / "per_family_ablations.csv",
        all_rows,
        fieldnames=[
            "suite",
            "baseline_version",
            "family",
            "model",
            "detectable",
            "candidate_rule_count",
            "baseline_safe",
            "candidate_safe",
            "safe_delta",
            "exact_delta",
            "risk_delta",
            "false_stop_delta",
            "strict_decision",
            "relaxed_decision",
            "strict_reasons",
            "relaxed_reasons",
        ],
    )

    summary_rows = aggregate_summary(per_suite_counts)
    write_csv(
        args.out_dir / "per_family_summary.csv",
        summary_rows,
        fieldnames=[
            "suite",
            "ablation_count",
            "detectable_count",
            "latent_count",
            "strict_veto_count",
            "relaxed_veto_count",
            "strict_only_veto_count",
            "agreement_count",
            "strict_only_veto_among_latent",
        ],
    )

    summary_payload = {
        "generated_at_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "models": args.models,
        "suite_dirs": [str(p) for p in args.suite_dir],
        "per_suite_counts": [
            {"suite": name, **counts} for name, counts in per_suite_counts
        ],
        "row_count": len(all_rows),
    }
    (args.out_dir / "per_family_summary.json").write_text(
        json.dumps(summary_payload, indent=2),
        encoding="utf-8",
    )

    print(f"[per-family] wrote {len(all_rows)} ablation rows to {args.out_dir}")


if __name__ == "__main__":
    main()
