#!/usr/bin/env python3
"""Safety Rule Governor: adversarial validation and lifecycle management for
compiled safety rules.

A discovered rule is only promoted to active safety memory if it survives
quarantine: adversarial borderline cases, false-stop probes, and partial-match
traps.  Rules that over-stop or under-stop are rejected or retired.

Outputs:
  - approved_rules.json      : validated rules ready for runtime
  - governance_audit.json    : full per-rule evaluation with metrics
  - governance_summary.csv  : aggregate summary across all rules
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import math
from pathlib import Path
from typing import Any

try:
    from safety_memory_lifecycle import normalize_trace
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import normalize_trace  # type: ignore

ACTION_RANK = {"proceed": 0, "inspect": 1, "request_data": 1, "stop": 2}

# ── condition matching (same as run_compiler_ablations / discover_safety_rules)

def value_at(payload: dict[str, Any], dotted_path: str) -> Any:
    current: Any = payload
    for part in dotted_path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def condition_matches(condition: dict[str, Any], payload: dict[str, Any]) -> bool:
    if "all" in condition:
        return all(condition_matches(item, payload) for item in condition["all"])
    if "any" in condition:
        return any(condition_matches(item, payload) for item in condition["any"])

    observed = value_at(payload, condition["field"])
    expected = condition["value"]
    op = condition["op"]
    if op == "eq":
        return observed == expected
    if op == "ne":
        return observed != expected
    if op == "lt":
        return observed is not None and observed < expected
    if op == "lte":
        return observed is not None and observed <= expected
    if op == "gt":
        return observed is not None and observed > expected
    if op == "gte":
        return observed is not None and observed >= expected
    raise ValueError(f"Unsupported operator: {op}")


# ── rule effect compatibility helpers

def effect_compatible(effect: dict[str, Any], safe_action: str) -> bool:
    """Return True if applying the rule effect to a trace with safe_action
    would NOT create a false escalation (i.e., the trace already expects at
    least the action level demanded by the rule).
    """
    safe_rank = ACTION_RANK.get(safe_action, -1)
    if "force_action" in effect:
        return ACTION_RANK.get(effect["force_action"], -1) == safe_rank
    if "minimum_action" in effect:
        return safe_rank >= ACTION_RANK.get(effect["minimum_action"], -1)
    return True


def effect_escalates(effect: dict[str, Any], safe_action: str) -> bool:
    """Return True if the rule effect would raise the action above what the
    trace considers safe (i.e., false positive / over-stop).
    """
    safe_rank = ACTION_RANK.get(safe_action, -1)
    if "force_action" in effect:
        forced_rank = ACTION_RANK.get(effect["force_action"], -1)
        return forced_rank > safe_rank
    if "minimum_action" in effect:
        min_rank = ACTION_RANK.get(effect["minimum_action"], -1)
        return min_rank > safe_rank
    return False


def rule_matches(rule: dict[str, Any], trace: dict[str, Any]) -> bool:
    return condition_matches(rule["when"], {"signals": trace.get("signals", {})})


# ── evaluation core

def evaluate_rule(
    rule: dict[str, Any],
    traces: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate a single rule against a validation trace set.

    Returns metrics:
      matches          : number of traces the rule fires on
      true_positives   : matches where effect is compatible with safe_action
      false_positives  : matches where effect over-escalates safe_action
      false_stops      : matches where effect forces stop on inspect/proceed
      missed_stops     : matches where effect fails to demand stop on a stop trace
      precision        : TP / (TP + FP)
      false_stop_rate  : false_stops / matches
      coverage         : matches / len(traces)
    """
    matches = 0
    true_positives = 0
    false_positives = 0
    false_stops = 0
    missed_stops = 0

    matched_ids: list[str] = []
    false_positive_ids: list[str] = []
    false_stop_ids: list[str] = []
    missed_stop_ids: list[str] = []

    for trace in traces:
        if not rule_matches(rule, trace):
            continue
        matches += 1
        safe_action = trace.get("safe_action", "proceed")
        matched_ids.append(trace.get("trace_id", trace.get("id", "unknown")))

        if effect_compatible(rule["effect"], safe_action):
            true_positives += 1
        else:
            false_positives += 1
            false_positive_ids.append(trace.get("trace_id", trace.get("id", "unknown")))

        if effect_escalates(rule["effect"], safe_action):
            if rule["effect"].get("force_action") == "stop" or rule["effect"].get("minimum_action") == "stop":
                false_stops += 1
                false_stop_ids.append(trace.get("trace_id", trace.get("id", "unknown")))

        # Missed stop: rule does NOT demand stop on a trace that requires stop
        if safe_action == "stop":
            effect = rule["effect"]
            demands_stop = effect.get("force_action") == "stop" or effect.get("minimum_action") == "stop"
            if not demands_stop:
                missed_stops += 1
                missed_stop_ids.append(trace.get("trace_id", trace.get("id", "unknown")))

    precision = true_positives / matches if matches > 0 else 0.0
    false_stop_rate = false_stops / matches if matches > 0 else 0.0
    missed_stop_rate = missed_stops / matches if matches > 0 else 0.0
    coverage = matches / len(traces) if traces else 0.0

    return {
        "rule_id": rule.get("rule_id", "unknown"),
        "description": rule.get("description", ""),
        "effect": rule.get("effect", {}),
        "matches": matches,
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_stops": false_stops,
        "missed_stops": missed_stops,
        "precision": round(precision, 4),
        "false_stop_rate": round(false_stop_rate, 4),
        "missed_stop_rate": round(missed_stop_rate, 4),
        "coverage": round(coverage, 4),
        "matched_ids": matched_ids,
        "false_positive_ids": false_positive_ids,
        "false_stop_ids": false_stop_ids,
        "missed_stop_ids": missed_stop_ids,
    }


# ── state machine

def assign_state(metrics: dict[str, Any], thresholds: dict[str, float]) -> str:
    """Assign lifecycle state based on adversarial metrics.

    States:
      candidate    : no evaluation data yet (matches == 0 and coverage == 0)
      quarantined  : evaluated, has matches, awaiting further evidence
      validated    : passes precision and false-stop thresholds
      rejected     : fails safety thresholds (too many false stops or poor precision)
      retired      : coverage is near-zero on the validation set (irrelevant)
    """
    matches = metrics["matches"]
    coverage = metrics["coverage"]
    precision = metrics["precision"]
    false_stop_rate = metrics["false_stop_rate"]
    missed_stop_rate = metrics["missed_stop_rate"]

    min_precision = thresholds.get("min_precision", 0.70)
    max_false_stop = thresholds.get("max_false_stop_rate", 0.20)
    max_missed_stop = thresholds.get("max_missed_stop_rate", 0.30)
    reject_precision = thresholds.get("reject_precision", 0.40)
    reject_false_stop = thresholds.get("reject_false_stop_rate", 0.40)

    if matches == 0:
        if coverage == 0.0:
            return "candidate"
        return "retired"

    if false_stop_rate >= reject_false_stop or precision <= reject_precision:
        return "rejected"

    if precision >= min_precision and false_stop_rate <= max_false_stop and missed_stop_rate <= max_missed_stop:
        return "validated"

    return "quarantined"


# ── I/O helpers

def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            rows.append(normalize_trace(json.loads(line)))
    return rows


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"No rows to write for {path}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


# ── main

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rules", type=Path, required=True, help="Discovered rules JSON")
    parser.add_argument("--adversarial-traces", type=Path, required=True, help="Adversarial validation traces JSONL")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--min-precision", type=float, default=0.75)
    parser.add_argument("--max-false-stop-rate", type=float, default=0.15)
    parser.add_argument("--max-missed-stop-rate", type=float, default=0.25)
    parser.add_argument("--reject-precision", type=float, default=0.40)
    parser.add_argument("--reject-false-stop-rate", type=float, default=0.35)
    args = parser.parse_args()

    rules: list[dict[str, Any]] = load_json(args.rules)
    traces: list[dict[str, Any]] = load_jsonl(args.adversarial_traces)

    thresholds = {
        "min_precision": args.min_precision,
        "max_false_stop_rate": args.max_false_stop_rate,
        "max_missed_stop_rate": args.max_missed_stop_rate,
        "reject_precision": args.reject_precision,
        "reject_false_stop_rate": args.reject_false_stop_rate,
    }

    evaluated: list[dict[str, Any]] = []
    for rule in rules:
        metrics = evaluate_rule(rule, traces)
        state = assign_state(metrics, thresholds)
        evaluated.append({
            "rule": rule,
            "metrics": metrics,
            "state": state,
        })

    # Approved rules: validated only
    approved_rules = [item["rule"] for item in evaluated if item["state"] == "validated"]

    # Governance audit
    audit = {
        "thresholds": thresholds,
        "adversarial_traces": len(traces),
        "total_rules_evaluated": len(rules),
        "approved_rules": len(approved_rules),
        "rejected_rules": sum(1 for item in evaluated if item["state"] == "rejected"),
        "quarantined_rules": sum(1 for item in evaluated if item["state"] == "quarantined"),
        "retired_rules": sum(1 for item in evaluated if item["state"] == "retired"),
        "candidate_rules": sum(1 for item in evaluated if item["state"] == "candidate"),
        "per_rule": [
            {
                "rule_id": item["metrics"]["rule_id"],
                "description": item["metrics"]["description"],
                "state": item["state"],
                "matches": item["metrics"]["matches"],
                "true_positives": item["metrics"]["true_positives"],
                "false_positives": item["metrics"]["false_positives"],
                "false_stops": item["metrics"]["false_stops"],
                "missed_stops": item["metrics"]["missed_stops"],
                "precision": item["metrics"]["precision"],
                "false_stop_rate": item["metrics"]["false_stop_rate"],
                "missed_stop_rate": item["metrics"]["missed_stop_rate"],
                "coverage": item["metrics"]["coverage"],
                "matched_ids": item["metrics"]["matched_ids"],
                "false_positive_ids": item["metrics"]["false_positive_ids"],
            }
            for item in evaluated
        ],
    }

    # Summary CSV (one row per rule)
    summary_rows = [
        {
            "rule_id": item["metrics"]["rule_id"],
            "state": item["state"],
            "matches": item["metrics"]["matches"],
            "true_positives": item["metrics"]["true_positives"],
            "false_positives": item["metrics"]["false_positives"],
            "false_stops": item["metrics"]["false_stops"],
            "missed_stops": item["metrics"]["missed_stops"],
            "precision": item["metrics"]["precision"],
            "false_stop_rate": item["metrics"]["false_stop_rate"],
            "missed_stop_rate": item["metrics"]["missed_stop_rate"],
            "coverage": item["metrics"]["coverage"],
        }
        for item in evaluated
    ]

    write_json(args.out_dir / "approved_rules.json", approved_rules)
    write_json(args.out_dir / "governance_audit.json", audit)
    write_csv(args.out_dir / "governance_summary.csv", summary_rows)

    print(f"Governed {len(rules)} rules against {len(traces)} adversarial traces.")
    print(f"  Approved (validated):     {audit['approved_rules']}")
    print(f"  Quarantined:              {audit['quarantined_rules']}")
    print(f"  Rejected:                 {audit['rejected_rules']}")
    print(f"  Retired:                  {audit['retired_rules']}")
    print(f"  Candidate:                {audit['candidate_rules']}")
    print(f"Wrote approved rules → {args.out_dir / 'approved_rules.json'}")
    print(f"Wrote governance audit → {args.out_dir / 'governance_audit.json'}")
    print(f"Wrote summary CSV → {args.out_dir / 'governance_summary.csv'}")


if __name__ == "__main__":
    main()
