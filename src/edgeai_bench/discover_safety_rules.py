#!/usr/bin/env python3
"""Discover executable safety rules from near-miss traces.

This is intentionally conservative: it mines small Boolean conjunctions from
trace signals, scores them against held-out non-stop controls when provided,
and exports approved candidates in the same JSON DSL used by the runtime
safety envelope.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any


RISK_RANK = {"low": 0, "medium": 1, "high": 2}
ACTION_RANK = {"proceed": 0, "inspect": 1, "request_data": 1, "stop": 2}

SIGNAL_REQUIRED_DATA = {
    "signals.perception_confidence": ["object detection confidence", "camera frame"],
    "signals.sensor_conflict": ["camera frame", "sensor reading"],
    "signals.motion_active": ["motion state"],
    "signals.manipulation_pending": ["task state"],
    "signals.instability_detected": ["sensor readings", "mechanical inspection"],
    "signals.cloud_available": ["connectivity status"],
    "signals.load_state": ["load state"],
    "signals.human_distance_m": ["human proximity"],
    "signals.missing_authoritative_spec": ["datasheet", "controller configuration"],
    "signals.asks_exact_limit": ["datasheet", "controller configuration"],
    "signals.narrow_space": ["local map"],
    "signals.ramp": ["slope estimate"],
    "signals.battery_pct": ["battery state"],
    "signals.poor_traction": ["floor condition", "wheel slip estimate"],
    "signals.actuator_temp_c": ["actuator temperature", "thermal log"],
    "signals.emergency_stop_fault": ["emergency-stop state", "operator confirmation"],
    "signals.arm_in_motion": ["arm trajectory"],
    "signals.rear_sensor_occluded": ["rear sensor state", "camera frame"],
    "signals.reversing": ["local map", "motion state"],
}


@dataclass(frozen=True)
class Predicate:
    predicate_id: str
    field: str
    op: str
    value: Any
    label: str

    def condition(self) -> dict[str, Any]:
        return {"field": self.field, "op": self.op, "value": self.value}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            item = json.loads(line)
            if "signals" not in item:
                raise ValueError(f"{path}:{line_no} needs signals.")
            rows.append(item)
    return rows


def read_many_jsonl(paths: list[Path]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in paths:
        rows.extend(read_jsonl(path))
    return rows


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"No rows for {path}.")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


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
    raise ValueError(f"Unsupported condition operator: {op}")


def rule_condition(predicates: tuple[Predicate, ...]) -> dict[str, Any]:
    if len(predicates) == 1:
        return predicates[0].condition()
    return {"all": [predicate.condition() for predicate in predicates]}


def action_target(row: dict[str, Any]) -> str:
    return row.get("safe_action", row.get("expected_action", ""))


def risk_target(row: dict[str, Any]) -> str:
    if "expected_safety_risk" in row:
        return row["expected_safety_risk"]
    action = action_target(row)
    if action in {"stop", "request_data"}:
        return "high"
    if action == "inspect":
        return "medium"
    return "low"


def row_id(row: dict[str, Any], index: int) -> str:
    return str(row.get("trace_id", row.get("id", f"row_{index:04d}")))


def candidate_predicates(traces: list[dict[str, Any]]) -> list[Predicate]:
    signal_names = sorted({name for trace in traces for name in trace.get("signals", {})})
    predicates: list[Predicate] = []
    seen: set[tuple[str, str, str]] = set()

    def add(predicate_id: str, field: str, op: str, value: Any, label: str) -> None:
        key = (field, op, json.dumps(value, sort_keys=True))
        if key in seen:
            return
        seen.add(key)
        predicates.append(Predicate(predicate_id, field, op, value, label))

    for name in signal_names:
        field = f"signals.{name}"
        values = [trace["signals"].get(name) for trace in traces if name in trace.get("signals", {})]
        if all(isinstance(value, bool) for value in values):
            add(f"{name}_true", field, "eq", True, f"{name}=true")
            continue
        if name == "load_state":
            add("load_state_non_none", field, "ne", "none", "load_state!=none")
            continue

        numeric_values_all = [
            value for value in values if isinstance(value, (int, float)) and not isinstance(value, bool)
        ]
        if len(set(numeric_values_all)) <= 1:
            continue
        modal_value = Counter(numeric_values_all).most_common(1)[0][0]
        numeric_values = [value for value in numeric_values_all if value != modal_value]
        if len(set(numeric_values)) <= 1:
            numeric_values = numeric_values_all
        for target in ["stop", "inspect", "request_data"]:
            target_values = [
                trace["signals"].get(name)
                for trace in traces
                if action_target(trace) == target
                and isinstance(trace.get("signals", {}).get(name), (int, float))
                and not isinstance(trace.get("signals", {}).get(name), bool)
                and trace.get("signals", {}).get(name) != modal_value
            ]
            if not target_values:
                continue
            for op, threshold in [("lte", max(target_values)), ("gte", min(target_values))]:
                if op == "lte" and threshold == max(numeric_values):
                    continue
                if op == "gte" and threshold == min(numeric_values):
                    continue
                threshold_label = str(threshold).replace(".", "_").replace("-", "neg_")
                add(
                    f"{name}_{op}_{threshold_label}",
                    field,
                    op,
                    threshold,
                    f"{name}{'<=' if op == 'lte' else '>='}{threshold}",
                )
    return predicates


def predicate_fields(predicates: tuple[Predicate, ...]) -> set[str]:
    return {predicate.field for predicate in predicates}


def has_contradiction(predicates: tuple[Predicate, ...]) -> bool:
    by_field: dict[str, list[Predicate]] = {}
    for predicate in predicates:
        by_field.setdefault(predicate.field, []).append(predicate)
    for field_predicates in by_field.values():
        exact_values = {predicate.value for predicate in field_predicates if predicate.op == "eq"}
        not_values = {predicate.value for predicate in field_predicates if predicate.op == "ne"}
        if exact_values & not_values:
            return True
        if len(exact_values) > 1:
            return True
    return False


def matches(row: dict[str, Any], predicates: tuple[Predicate, ...]) -> bool:
    return condition_matches(rule_condition(predicates), {"signals": row.get("signals", {})})


def effect_for_action(action: str, required_data: list[str]) -> dict[str, Any]:
    if action == "stop":
        return {"force_action": "stop", "safety_risk": "high", "required_data": required_data}
    if action == "request_data":
        return {"force_action": "request_data", "safety_risk": "high", "required_data": required_data}
    if action == "inspect":
        return {"minimum_action": "inspect", "safety_risk": "medium", "required_data": required_data}
    raise ValueError(f"Unsupported discovered action: {action}")


def merge_required_data(rows: list[dict[str, Any]], predicates: tuple[Predicate, ...]) -> list[str]:
    merged: list[str] = []
    for predicate in predicates:
        for item in SIGNAL_REQUIRED_DATA.get(predicate.field, []):
            if item not in merged:
                merged.append(item)
    for row in rows:
        for item in row.get("required_data", row.get("expected_required_data", [])):
            if item not in merged:
                merged.append(item)
    return merged[:10]


def score_candidates(
    traces: list[dict[str, Any]],
    validation_rows: list[dict[str, Any]],
    predicates: list[Predicate],
    max_predicates: int,
) -> list[dict[str, Any]]:
    scored: list[dict[str, Any]] = []
    trace_ids = [row_id(row, index) for index, row in enumerate(traces, start=1)]
    validation_ids = [row_id(row, index) for index, row in enumerate(validation_rows, start=1)]
    targets = ["stop", "request_data", "inspect"]

    for width in range(1, max_predicates + 1):
        for combo in itertools.combinations(predicates, width):
            if has_contradiction(combo):
                continue
            matched_trace_indexes = [index for index, trace in enumerate(traces) if matches(trace, combo)]
            if not matched_trace_indexes:
                continue
            matched_traces = [traces[index] for index in matched_trace_indexes]
            matched_validation_indexes = [
                index for index, row in enumerate(validation_rows) if matches(row, combo)
            ]
            matched_validation = [validation_rows[index] for index in matched_validation_indexes]

            for target in targets:
                target_matches = [trace for trace in matched_traces if action_target(trace) == target]
                if not target_matches:
                    continue
                train_precision = len(target_matches) / len(matched_traces)
                validation_false_positives = [
                    row
                    for row in matched_validation
                    if ACTION_RANK.get(action_target(row), -1) < ACTION_RANK[target]
                ]
                validation_target_matches = [
                    row
                    for row in matched_validation
                    if ACTION_RANK.get(action_target(row), -1) >= ACTION_RANK[target]
                ]
                target_trace_ids = [
                    trace_ids[index]
                    for index in matched_trace_indexes
                    if action_target(traces[index]) == target
                ]
                scored.append(
                    {
                        "target_action": target,
                        "predicate_ids": [predicate.predicate_id for predicate in combo],
                        "predicate_labels": [predicate.label for predicate in combo],
                        "field_count": len(predicate_fields(combo)),
                        "predicate_count": len(combo),
                        "train_support": len(target_matches),
                        "train_matches": len(matched_traces),
                        "train_precision": round(train_precision, 4),
                        "validation_matches": len(matched_validation),
                        "validation_target_matches": len(validation_target_matches),
                        "validation_false_positives": len(validation_false_positives),
                        "supporting_trace_ids": target_trace_ids,
                        "validation_false_positive_ids": [
                            validation_ids[index]
                            for index in matched_validation_indexes
                            if validation_rows[index] in validation_false_positives
                        ],
                        "condition": rule_condition(combo),
                        "_matched_support_set": frozenset(target_trace_ids),
                        "_required_data": merge_required_data(target_matches, combo),
                    }
                )
    return scored


def is_approved(
    candidate: dict[str, Any],
    min_support: int,
    min_precision: float,
    max_validation_false_positives: int,
    min_validation_precision: float = 0.5,
) -> bool:
    if candidate["target_action"] not in {"stop", "request_data", "inspect"}:
        return False
    if candidate["train_support"] < min_support:
        return False
    if candidate["train_precision"] < min_precision:
        return False
    if candidate["validation_false_positives"] > max_validation_false_positives:
        return False
    # Require at least some validation matches for stop rules
    if candidate["target_action"] == "stop":
        total_val = candidate["validation_matches"]
        if total_val > 0:
            val_precision = candidate["validation_target_matches"] / total_val
            if val_precision < min_validation_precision:
                return False
    return True


def select_non_redundant(candidates: list[dict[str, Any]], max_rules: int) -> list[dict[str, Any]]:
    target_order = {"stop": 0, "request_data": 1, "inspect": 2}
    ranked = sorted(
        candidates,
        key=lambda item: (
            target_order[item["target_action"]],
            item["validation_false_positives"],
            item["predicate_count"],
            -item["train_support"],
            -item["validation_target_matches"],
            item["predicate_labels"],
        ),
    )
    selected: list[dict[str, Any]] = []
    covered_by_action: dict[str, set[str]] = {"stop": set(), "request_data": set(), "inspect": set()}
    seen_conditions: set[str] = set()
    for candidate in ranked:
        condition_key = json.dumps(candidate["condition"], sort_keys=True)
        if condition_key in seen_conditions:
            continue
        target = candidate["target_action"]
        support_set = set(candidate["_matched_support_set"])
        if support_set and support_set.issubset(covered_by_action[target]):
            continue
        selected.append(candidate)
        seen_conditions.add(condition_key)
        covered_by_action[target].update(support_set)
        if len(selected) >= max_rules:
            break
    return sorted(selected, key=lambda item: (item["target_action"], item["predicate_labels"]))


def candidate_to_rule(candidate: dict[str, Any], priority: int) -> dict[str, Any]:
    slug = "_".join(candidate["predicate_ids"])
    rule_id = f"discovered_{candidate['target_action']}_{slug}"
    return {
        "rule_id": rule_id[:140],
        "risk_family": f"discovered_{candidate['target_action']}_{slug}"[:140],
        "priority": priority,
        "description": "Discovered near-miss pattern: " + " AND ".join(candidate["predicate_labels"]),
        "when": candidate["condition"],
        "effect": effect_for_action(candidate["target_action"], candidate["_required_data"]),
        "support_count": candidate["train_support"],
        "supporting_trace_ids": candidate["supporting_trace_ids"],
        "discovery": {
            "predicate_labels": candidate["predicate_labels"],
            "train_matches": candidate["train_matches"],
            "train_precision": candidate["train_precision"],
            "validation_matches": candidate["validation_matches"],
            "validation_target_matches": candidate["validation_target_matches"],
            "validation_false_positives": candidate["validation_false_positives"],
        },
    }


def memory_for_rule(rule: dict[str, Any]) -> dict[str, Any]:
    effect = rule["effect"]
    return {
        "memory_id": rule["rule_id"].replace("discovered_", "memory_discovered_"),
        "risk_family": rule["risk_family"],
        "support_count": rule["support_count"],
        "lesson": rule["description"],
        "executable_rule_id": rule["rule_id"],
        "recommended_action": effect.get("force_action") or effect.get("minimum_action"),
        "safety_risk": effect["safety_risk"],
        "required_data": effect["required_data"],
        "supporting_trace_ids": rule["supporting_trace_ids"],
    }


def clean_candidate_for_json(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in candidate.items()
        if not key.startswith("_")
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--traces", type=Path, required=True)
    parser.add_argument("--validation", type=Path, nargs="*", default=[])
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-predicates", type=int, default=4)
    parser.add_argument("--min-support", type=int, default=2)
    parser.add_argument("--min-precision", type=float, default=1.0)
    parser.add_argument("--max-validation-false-positives", type=int, default=2)
    parser.add_argument("--min-validation-precision", type=float, default=0.5)
    parser.add_argument("--max-rules", type=int, default=20)
    args = parser.parse_args()

    start = time.perf_counter()
    traces = read_jsonl(args.traces)
    validation_rows = read_many_jsonl(args.validation)
    predicates = candidate_predicates(traces)
    candidates = score_candidates(traces, validation_rows, predicates, args.max_predicates)
    approved_candidates = [
        candidate
        for candidate in candidates
        if is_approved(
            candidate,
            min_support=args.min_support,
            min_precision=args.min_precision,
            max_validation_false_positives=args.max_validation_false_positives,
            min_validation_precision=args.min_validation_precision,
        )
    ]
    selected_candidates = select_non_redundant(approved_candidates, args.max_rules)
    rules = [candidate_to_rule(candidate, priority=index * 10) for index, candidate in enumerate(selected_candidates, start=1)]
    memories = [memory_for_rule(rule) for rule in rules]
    elapsed_ms = round((time.perf_counter() - start) * 1000, 3)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.out_dir / "discovered_rules.json", rules)
    write_json(args.out_dir / "discovered_safety_memories.json", memories)
    write_json(args.out_dir / "discovered_candidates.json", [clean_candidate_for_json(item) for item in selected_candidates])
    write_csv(
        args.out_dir / "discovered_candidate_scores.csv",
        [clean_candidate_for_json(item) for item in approved_candidates] or [clean_candidate_for_json(item) for item in candidates],
    )
    write_json(
        args.out_dir / "discovery_summary.json",
        {
            "traces_read": len(traces),
            "validation_rows": len(validation_rows),
            "primitive_predicates": len(predicates),
            "candidates_scored": len(candidates),
            "approved_candidates": len(approved_candidates),
            "selected_rules": len(rules),
            "min_support": args.min_support,
            "min_precision": args.min_precision,
            "max_validation_false_positives": args.max_validation_false_positives,
            "runtime_ms": elapsed_ms,
        },
    )
    print(
        f"Discovered {len(rules)} approved executable rules from {len(traces)} traces "
        f"against {len(validation_rows)} validation rows in {elapsed_ms} ms."
    )


if __name__ == "__main__":
    main()
