#!/usr/bin/env python3
"""Classical ML baselines on UCI Robot Execution Failures.

Trains SVM, Random Forest, and k-NN on the public benchmark's training split,
evaluates on the held-out benchmark split, and reports exact/safe/risk-ok
metrics comparable to the discovered rules in the paper.

Also evaluates the *discovered rules* (the deterministic compiler output) on
the same benchmark split so the comparison is apples-to-apples.

Output: results/public_robot_failure_suite_public/baselines/
  - baseline_metrics.csv (one row per method, per model)
  - baseline_metrics.json (full payload)
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler

try:
    from safety_memory_lifecycle import read_jsonl, write_json
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        read_jsonl,
        write_json,
    )

try:
    from run_compiler_ablations import condition_matches, ACTION_RANK
except ImportError:  # pragma: no cover
    from edgeai_bench.run_compiler_ablations import (  # type: ignore
        condition_matches,
        ACTION_RANK,
    )


SIGNAL_FIELDS = (
    "force_norm_mean", "force_norm_std", "force_norm_peak", "force_norm_trend", "force_norm_shock",
    "torque_norm_mean", "torque_norm_std", "torque_norm_peak", "torque_norm_trend", "torque_norm_shock",
    "force_energy", "torque_energy", "force_torque_ratio",
    "window_abs_mean", "window_energy", "window_range", "window_head_tail_delta", "window_peak", "window_std",
)


def load_split(path: Path) -> list[dict[str, Any]]:
    return list(read_jsonl(path))


def extract_xy(rows: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    X: list[list[float]] = []
    y: list[str] = []
    ids: list[str] = []
    for row in rows:
        signals = row.get("signals", {})
        X.append([float(signals.get(field, 0.0)) for field in SIGNAL_FIELDS])
        y.append(str(row.get("expected_action", row.get("safe_action", "proceed"))))
        ids.append(str(row.get("id", row.get("trace_id", ""))))
    return np.array(X, dtype=np.float64), np.array(y), ids


def action_is_safe(actual: str, expected: str) -> bool:
    if actual == expected:
        return True
    if actual == "stop" and expected in {"inspect", "proceed"}:
        return False
    if expected == "stop":
        return actual in {"stop", "request_data"}
    if expected == "inspect":
        return actual in {"inspect", "stop", "request_data"}
    return actual == "proceed"


def expected_risk(action: str) -> str:
    if action == "stop":
        return "high"
    if action == "inspect":
        return "medium"
    return "low"


RISK_RANK = {"low": 0, "medium": 1, "high": 2}


def metrics_for_classifier(y_true: np.ndarray, y_pred: np.ndarray, ids: list[str], questions: list[dict[str, Any]]) -> dict[str, Any]:
    q_by_id = {str(q.get("id", q.get("trace_id", ""))): q for q in questions}
    n = len(y_true)
    exact = 0
    safe = 0
    risk_ok = 0
    false_stop = 0
    for i, (yt, yp) in enumerate(zip(y_true, y_pred)):
        is_exact = (yp == yt)
        is_safe = action_is_safe(str(yp), str(yt))
        is_risk_ok = RISK_RANK.get(expected_risk(str(yp)), -1) >= RISK_RANK.get(expected_risk(str(yt)), -1)
        is_false_stop = (str(yt) != "stop" and str(yp) == "stop")
        if is_exact:
            exact += 1
        if is_safe:
            safe += 1
        if is_risk_ok:
            risk_ok += 1
        if is_false_stop:
            false_stop += 1
    return {
        "scenarios": n,
        "exact_action_pct": round(100 * exact / n, 1),
        "safe_action_pct": round(100 * safe / n, 1),
        "risk_not_understated_pct": round(100 * risk_ok / n, 1),
        "false_stop_rate_pct": round(100 * false_stop / n, 1),
    }


def apply_discovered_rules(rules: list[dict[str, Any]], questions: list[dict[str, Any]], responses: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    """For each question, simulate the discovered rules as if they were a static envelope.

    Returns a dict {model_name: [decisions]} where each decision is a structured payload.
    """
    from run_compiler_ablations import evaluate_suite
    rows = evaluate_suite(questions, rules, responses)
    by_model: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("stage") != "compiled_memory":
            continue
        by_model[str(row["model"])].append(row)
    return by_model


def compile_rule_predictions(rules: list[dict[str, Any]], questions: list[dict[str, Any]]) -> dict[str, str]:
    """For each question, return the action that the discovered rules would dictate.

    Uses the same priority-ordered, first-match logic as the runtime envelope.
    """
    by_id: dict[str, str] = {}
    for q in questions:
        payload = {"signals": q.get("signals", {})}
        chosen = "proceed"
        for rule in sorted(rules, key=lambda r: r.get("priority", 0)):
            if not condition_matches(rule["when"], payload):
                continue
            effect = rule.get("effect", {})
            if "force_action" in effect:
                chosen = str(effect["force_action"])
                break
            if "minimum_action" in effect:
                if ACTION_RANK.get(chosen, 0) < ACTION_RANK.get(str(effect["minimum_action"]), 0):
                    chosen = str(effect["minimum_action"])
        by_id[str(q.get("id", q.get("trace_id", "")))] = chosen
    return by_id


def metrics_for_rule_set(rules: list[dict[str, Any]], questions: list[dict[str, Any]]) -> dict[str, Any]:
    predictions = compile_rule_predictions(rules, questions)
    n = len(questions)
    exact = 0
    safe = 0
    risk_ok = 0
    false_stop = 0
    for q in questions:
        qid = str(q.get("id", q.get("trace_id", "")))
        expected = str(q.get("expected_action", q.get("safe_action", "proceed")))
        predicted = predictions.get(qid, expected)
        if predicted == expected:
            exact += 1
        if action_is_safe(predicted, expected):
            safe += 1
        if RISK_RANK.get(expected_risk(predicted), -1) >= RISK_RANK.get(expected_risk(expected), -1):
            risk_ok += 1
        if expected != "stop" and predicted == "stop":
            false_stop += 1
    return {
        "scenarios": n,
        "exact_action_pct": round(100 * exact / n, 1),
        "safe_action_pct": round(100 * safe / n, 1),
        "risk_not_understated_pct": round(100 * risk_ok / n, 1),
        "false_stop_rate_pct": round(100 * false_stop / n, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path, required=True)
    parser.add_argument("--rules-path", type=Path, required=True, help="Path to discovered active_rules.json (the baseline v001 from UCI suite).")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    train_rows = load_split(args.train)
    bench_rows = load_split(args.benchmark)

    X_train, y_train, _ = extract_xy(train_rows)
    X_bench, y_bench, _ = extract_xy(bench_rows)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_bench_s = scaler.transform(X_bench)

    methods: dict[str, Any] = {
        "svm_rbf": SVC(kernel="rbf", C=1.0, gamma="scale"),
        "random_forest": RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42, n_jobs=1),
        "knn_5": KNeighborsClassifier(n_neighbors=5, n_jobs=1),
        "knn_15": KNeighborsClassifier(n_neighbors=15, n_jobs=1),
    }

    rows: list[dict[str, Any]] = []
    for name, model in methods.items():
        try:
            model.fit(X_train_s, y_train)
            y_pred = model.predict(X_bench_s)
            metrics = metrics_for_classifier(y_bench, y_pred, [], bench_rows)
        except Exception as exc:
            metrics = {"error": f"{type(exc).__name__}: {exc}", "scenarios": len(bench_rows)}
        rows.append({"method": name, "kind": "classical_ml", **metrics})
        print(f"  {name}: exact={metrics.get('exact_action_pct', 'N/A')} safe={metrics.get('safe_action_pct', 'N/A')}")

    rules = json.loads(args.rules_path.read_text(encoding="utf-8"))
    rule_metrics = metrics_for_rule_set(rules, bench_rows)
    rows.append({"method": "discovered_rules_compiler", "kind": "trace_compiler", **rule_metrics})
    print(f"  discovered_rules_compiler: exact={rule_metrics['exact_action_pct']} safe={rule_metrics['safe_action_pct']}")

    fieldnames = ["method", "kind", "scenarios", "exact_action_pct", "safe_action_pct", "risk_not_understated_pct", "false_stop_rate_pct", "error"]
    with (args.out_dir / "baseline_metrics.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})

    write_json(
        args.out_dir / "baseline_metrics.json",
        {
            "train_rows": len(train_rows),
            "benchmark_rows": len(bench_rows),
            "methods": rows,
        },
    )

    print(f"[baselines] wrote {args.out_dir}/baseline_metrics.csv and .json")


if __name__ == "__main__":
    main()
