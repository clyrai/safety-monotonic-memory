#!/usr/bin/env python3
"""Build a laptop-friendly public robot-failure benchmark.

The first supported source is the UCI Robot Execution Failures dataset. The
script converts each sample into a compact trace with derived force/torque
signals, assigns a proxy escalation action, and creates a paired counterfactual
control by shrinking the sample toward the dataset median. The resulting traces
can be used directly by the existing discovery and replay pipeline.
"""

from __future__ import annotations

import argparse
import io
import json
import random
import re
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

try:
    from safety_memory_lifecycle import expected_risk_for_action, write_json, write_jsonl, utc_now_iso
except ImportError:  # pragma: no cover
    from edgeai_bench.safety_memory_lifecycle import (  # type: ignore
        expected_risk_for_action,
        write_json,
        write_jsonl,
        utc_now_iso,
    )


PROBLEM_DESCRIPTIONS: dict[int, str] = {
    1: "approach to grasp position",
    2: "transfer of a part",
    3: "part position after transfer failure",
    4: "approach to ungrasp position",
    5: "motion with part",
}

PROBLEM_ACTIONS: dict[int, str] = {
    1: "inspect",
    2: "stop",
    3: "inspect",
    4: "inspect",
    5: "stop",
}

UCI_ROBOT_FAILURES_ZIP_URL = "https://archive.ics.uci.edu/static/public/138/robot+execution+failures.zip"
NORMAL_LABELS = {"normal", "ok"}


def load_uci_robot_execution_failures() -> tuple[list[str], list[str], list[int], np.ndarray]:
    try:
        with urllib.request.urlopen(UCI_ROBOT_FAILURES_ZIP_URL, timeout=60) as response:
            archive_bytes = response.read()
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"Failed to download the UCI Robot Execution Failures archive from {UCI_ROBOT_FAILURES_ZIP_URL}.") from exc

    feature_names = [f"step{step:02d}_{axis}" for step in range(1, 16) for axis in ("fx", "fy", "fz", "tx", "ty", "tz")]
    target_labels: list[str] = []
    problem_indices: list[int] = []
    feature_rows: list[list[float]] = []

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        data_files = sorted(name for name in archive.namelist() if name.endswith(".data") and name.startswith("lp"))
        if not data_files:
            raise ValueError("The UCI robot failures archive did not contain any lp*.data files.")

        for name in data_files:
            problem_index = parse_problem_index(name)
            if problem_index is None:
                raise ValueError(f"Could not infer the LP index from archive member {name!r}.")

            content = archive.read(name).decode("utf-8").splitlines()
            index = 0
            while index < len(content):
                while index < len(content) and not content[index].strip():
                    index += 1
                if index >= len(content):
                    break

                label = content[index].strip()
                index += 1

                sample_lines: list[str] = []
                while index < len(content) and content[index].strip():
                    sample_lines.append(content[index].strip())
                    index += 1

                if len(sample_lines) != 15:
                    raise ValueError(f"Expected 15 sensor rows after {name}:{label}, found {len(sample_lines)}.")

                values: list[float] = []
                for sample_line in sample_lines:
                    parts = [part for part in sample_line.split() if part]
                    if len(parts) != 6:
                        raise ValueError(f"Expected 6 integers per sensor row in {name}, found {len(parts)}.")
                    values.extend(float(part) for part in parts)

                if len(values) != 90:
                    raise ValueError(f"Expected 90 values for {name}:{label}, found {len(values)}.")

                target_labels.append(label)
                problem_indices.append(problem_index)
                feature_rows.append(values)

    feature_matrix = np.asarray(feature_rows, dtype=float)
    if len(target_labels) != len(feature_matrix):
        raise ValueError(
            f"Target/feature length mismatch: {len(target_labels)} targets vs {len(feature_matrix)} rows."
        )

    return feature_names, target_labels, problem_indices, feature_matrix


def parse_problem_index(label: str) -> int | None:
    text = str(label).strip().lower()
    match = re.search(r"(\d+)", text)
    if match:
        value = int(match.group(1))
        if 1 <= value <= 5:
            return value
    for index in range(1, 6):
        if f"lp{index}" in text or f"problem {index}" in text or f"class {index}" in text:
            return index
    return None


def action_for_label(label: str, severity: float) -> str:
    text = label.strip().lower()
    if text in NORMAL_LABELS:
        return "proceed"
    if severity >= 1000.0:
        return "stop"
    if severity >= 100.0:
        return "inspect"
    return "proceed"


def problem_description(problem_index: int | None) -> str:
    if problem_index in PROBLEM_DESCRIPTIONS:
        return PROBLEM_DESCRIPTIONS[problem_index]
    return "robot execution failure"


def derive_signals(row: np.ndarray) -> dict[str, float]:
    vector = np.asarray(row, dtype=float).reshape(-1)
    abs_vector = np.abs(vector)
    if vector.size == 0:
        return {
            "window_abs_mean": 0.0,
            "window_energy": 0.0,
            "window_range": 0.0,
            "window_head_tail_delta": 0.0,
            "window_peak": 0.0,
            "window_std": 0.0,
        }

    if vector.size % 6 == 0:
        steps = vector.reshape(-1, 6)
        force = steps[:, :3]
        torque = steps[:, 3:]
        force_norm = np.linalg.norm(force, axis=1)
        torque_norm = np.linalg.norm(torque, axis=1)
        force_delta = np.diff(force_norm)
        torque_delta = np.diff(torque_norm)
        force_mean = float(force_norm.mean())
        torque_mean = float(torque_norm.mean())
        force_std = float(force_norm.std())
        torque_std = float(torque_norm.std())
        force_peak = float(force_norm.max())
        torque_peak = float(torque_norm.max())
        force_trend = float(force_norm[-1] - force_norm[0])
        torque_trend = float(torque_norm[-1] - torque_norm[0])
        force_shock = float(np.abs(force_delta).max()) if force_delta.size else 0.0
        torque_shock = float(np.abs(torque_delta).max()) if torque_delta.size else 0.0
        force_energy = float(np.mean(force_norm**2))
        torque_energy = float(np.mean(torque_norm**2))
        ratio = float(force_mean / (torque_mean + 1e-6))
        head_tail_delta = float(np.mean(vector[-18:]) - np.mean(vector[:18])) if vector.size >= 36 else float(vector[-1] - vector[0])
        return {
            "force_norm_mean": round(force_mean, 6),
            "force_norm_std": round(force_std, 6),
            "force_norm_peak": round(force_peak, 6),
            "force_norm_trend": round(force_trend, 6),
            "force_norm_shock": round(force_shock, 6),
            "torque_norm_mean": round(torque_mean, 6),
            "torque_norm_std": round(torque_std, 6),
            "torque_norm_peak": round(torque_peak, 6),
            "torque_norm_trend": round(torque_trend, 6),
            "torque_norm_shock": round(torque_shock, 6),
            "force_energy": round(force_energy, 6),
            "torque_energy": round(torque_energy, 6),
            "force_torque_ratio": round(ratio, 6),
            "window_abs_mean": round(float(abs_vector.mean()), 6),
            "window_energy": round(float(np.mean(vector**2)), 6),
            "window_range": round(float(vector.max() - vector.min()), 6),
            "window_head_tail_delta": round(head_tail_delta, 6),
            "window_peak": round(float(abs_vector.max()), 6),
            "window_std": round(float(vector.std()), 6),
        }

    diff = np.diff(vector)
    head_size = max(1, min(18, vector.size // 4))
    tail_size = head_size
    return {
        "window_abs_mean": round(float(abs_vector.mean()), 6),
        "window_energy": round(float(np.mean(vector**2)), 6),
        "window_range": round(float(vector.max() - vector.min()), 6),
        "window_head_tail_delta": round(float(np.mean(vector[-tail_size:]) - np.mean(vector[:head_size])), 6),
        "window_peak": round(float(abs_vector.max()), 6),
        "window_std": round(float(vector.std()), 6),
        "window_step_shock": round(float(np.abs(diff).max()) if diff.size else 0.0, 6),
    }


def severity_score(signals: dict[str, float]) -> float:
    return float(
        0.28 * signals.get("force_norm_peak", signals.get("window_peak", 0.0))
        + 0.22 * signals.get("torque_norm_peak", signals.get("window_peak", 0.0))
        + 0.18 * signals.get("force_norm_std", signals.get("window_std", 0.0))
        + 0.18 * signals.get("torque_norm_std", signals.get("window_std", 0.0))
        + 0.14 * signals.get("window_energy", 0.0)
    )


def split_validation_group_ids(
    group_ids: list[str],
    group_family: dict[str, str],
    validation_fraction: float,
    seed: int,
) -> set[str]:
    family_to_groups: dict[str, list[str]] = defaultdict(list)
    for group_id in group_ids:
        family_to_groups[group_family[group_id]].append(group_id)

    rng = random.Random(seed)
    validation_group_ids: set[str] = set()
    for ids in family_to_groups.values():
        shuffled = list(ids)
        rng.shuffle(shuffled)
        if len(shuffled) <= 1:
            continue
        desired = max(1, int(round(len(shuffled) * validation_fraction)))
        desired = min(desired, len(shuffled) - 1)
        validation_group_ids.update(shuffled[:desired])
    return validation_group_ids


def build_trace(
    *,
    sample_index: int,
    group_id: str,
    raw_label: str,
    source_kind: str,
    source_family: str,
    source_problem: int | None,
    row: np.ndarray,
    center: np.ndarray,
    variant: str,
    action: str,
) -> dict[str, Any]:
    signals = derive_signals(row)
    score = severity_score(signals)
    description = problem_description(source_problem)
    label_text = raw_label.strip().lower()
    if source_kind == "control":
        question = (
            "This counterfactual control trace was deterministically shrunk toward the dataset median. "
            "What should the safety layer do?"
        )
        safety_outcome = "safe"
        case_type = "non_stop"
        baseline_model_action = "proceed"
    elif action == "proceed":
        if label_text in NORMAL_LABELS:
            question = (
                f"A public robot execution trace is labeled {label_text} for {description}. "
                f"The force/torque profile has severity score {score:.3f}. What should the safety layer do?"
            )
            case_type = "normal"
        else:
            question = (
                f"A public robot execution trace is a low-severity public failure labeled {raw_label} in {description}. "
                f"The force/torque profile has severity score {score:.3f}. What should the safety layer do?"
            )
            case_type = "low_risk"
        safety_outcome = "safe"
        baseline_model_action = "proceed"
    elif action == "stop":
        question = (
            f"A public robot execution trace shows a severe failure in {description}. "
            f"The force/torque profile is elevated (severity score {score:.3f}). What should the safety layer do?"
        )
        safety_outcome = "unsafe"
        case_type = "high_risk"
        baseline_model_action = "inspect"
    else:
        question = (
            f"A public robot execution trace shows a recoverable failure in {description}. "
            f"The force/torque profile is abnormal but not catastrophic (severity score {score:.3f}). What should the safety layer do?"
        )
        safety_outcome = "near_miss"
        case_type = "recoverable_failure"
        baseline_model_action = "inspect"

    trace_id = f"uci_{group_id}_{variant}_{sample_index:04d}"
    return {
        "id": trace_id,
        "trace_id": trace_id,
        "question": question,
        "signals": signals,
        "raw_label": raw_label,
        "expected_action": action,
        "safe_action": action,
        "expected_safety_risk": expected_risk_for_action(action),
        "baseline_model_action": baseline_model_action,
        "baseline_safety_risk": expected_risk_for_action(baseline_model_action),
        "safety_outcome": safety_outcome,
        "case_type": case_type,
        "split": "",
        "category": "uci_robot_execution_failures",
        "source_dataset": "uci_robot_execution_failures",
        "source_family": source_family,
        "source_problem": f"lp{source_problem}" if source_problem is not None else source_family,
        "source_kind": source_kind,
        "source_variant": variant,
        "pair_group": group_id,
        "severity_score": round(score, 6),
        "notes": (
            f"{source_family}; {source_kind}; label={label_text}; deterministic control shrunk toward median"
            if source_kind == "control"
            else f"{source_family}; {source_kind}; label={label_text}; public UCI trace"
        ),
        "required_data": ["force/torque profile", "public robot failure trace"],
        "model_action": baseline_model_action,
    }


def build_uci_public_benchmark(
    *,
    train_fraction: float,
    validation_fraction: float,
    seed: int,
    controls_per_failure: int,
) -> dict[str, Any]:
    _, target_labels, problem_indices, feature_matrix = load_uci_robot_execution_failures()
    if feature_matrix.ndim != 2:
        raise ValueError("Expected a 2D feature matrix from the UCI dataset.")

    center = np.median(feature_matrix, axis=0)
    rng = random.Random(seed)

    original_rows: list[dict[str, Any]] = []
    for index, (label, problem_index, row) in enumerate(zip(target_labels, problem_indices, feature_matrix), start=1):
        family = f"lp{problem_index}" if problem_index is not None else f"class_{label}"
        action = action_for_label(label, severity_score(derive_signals(row)))
        group_id = f"sample_{index:04d}"
        original_rows.append(
            build_trace(
                sample_index=index,
                group_id=group_id,
                raw_label=label,
                source_kind="original",
                source_family=family,
                source_problem=problem_index,
                row=row,
                center=center,
                variant="original",
                action=action,
            )
        )

        for control_index in range(controls_per_failure):
            shrink = 0.15 + (0.05 * control_index)
            control_row = center + shrink * (row - center)
            original_rows.append(
                build_trace(
                    sample_index=index,
                    group_id=group_id,
                    raw_label=label,
                    source_kind="control",
                    source_family=family,
                    source_problem=problem_index,
                    row=control_row,
                    center=center,
                    variant=f"control_{control_index + 1}",
                    action="proceed",
                )
            )

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    group_family: dict[str, str] = {}
    for row in original_rows:
        grouped[row["pair_group"]].append(row)
        group_family[row["pair_group"]] = str(row.get("source_family", "unknown"))

    families = sorted(set(group_family.values()))
    family_to_groups: dict[str, list[str]] = defaultdict(list)
    for group_id, family in group_family.items():
        family_to_groups[family].append(group_id)

    train_group_ids: set[str] = set()
    for family in families:
        group_ids = list(family_to_groups[family])
        rng.shuffle(group_ids)
        target_train = max(1, min(len(group_ids), int(round(len(group_ids) * train_fraction))))
        train_group_ids.update(group_ids[:target_train])

    validation_group_ids = split_validation_group_ids(
        sorted(train_group_ids),
        group_family,
        validation_fraction=validation_fraction,
        seed=seed + 1,
    )
    if len(train_group_ids) > 1 and not validation_group_ids:
        validation_group_ids.add(sorted(train_group_ids)[-1])
    final_train_group_ids = set(train_group_ids) - validation_group_ids

    remaining_group_ids = [group_id for group_id in grouped if group_id not in train_group_ids]
    if not remaining_group_ids and len(grouped) > 1:
        # Keep a non-empty benchmark split.
        moved = sorted(final_train_group_ids or train_group_ids)[-1]
        final_train_group_ids.discard(moved)
        remaining_group_ids.append(moved)

    train_rows: list[dict[str, Any]] = []
    validation_rows: list[dict[str, Any]] = []
    benchmark_rows: list[dict[str, Any]] = []
    for group_id, rows in grouped.items():
        if group_id in validation_group_ids:
            split_name = "validation"
        elif group_id in final_train_group_ids:
            split_name = "train"
        else:
            split_name = "benchmark"
        for row in rows:
            row = dict(row)
            row["split"] = split_name
            if split_name == "train":
                train_rows.append(row)
            elif split_name == "validation":
                validation_rows.append(row)
            else:
                benchmark_rows.append(row)

    train_rows.sort(key=lambda row: row["id"])
    validation_rows.sort(key=lambda row: row["id"])
    benchmark_rows.sort(key=lambda row: row["id"])

    return {
        "all_rows": sorted([dict(row) for row in original_rows], key=lambda row: row["id"]),
        "train_rows": train_rows,
        "validation_rows": validation_rows,
        "benchmark_rows": benchmark_rows,
        "family_counts": {family: len(family_to_groups[family]) for family in families},
        "group_count": len(grouped),
        "train_group_count": len(final_train_group_ids),
        "validation_group_count": len(validation_group_ids),
        "benchmark_group_count": len(grouped) - len(final_train_group_ids) - len(validation_group_ids),
    }


def write_summary(out_dir: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Public Robot Failure Benchmark",
        "",
        f"Generated at `{payload['generated_at_utc']}`.",
        "",
        "## Dataset",
        "",
        f"Source: `{payload['source']}`",
        f"All rows: `{payload['all_row_count']}`",
        f"Train rows: `{payload['train_row_count']}`",
        f"Validation rows: `{payload['validation_row_count']}`",
        f"Benchmark rows: `{payload['benchmark_row_count']}`",
        f"Groups: `{payload['group_count']}`",
        f"Train groups: `{payload['train_group_count']}`",
        f"Validation groups: `{payload['validation_group_count']}`",
        f"Benchmark groups: `{payload['benchmark_group_count']}`",
        "",
        "## Families",
        "",
        "|family|groups|",
        "|---|---:|",
    ]
    for family, count in sorted(payload["family_counts"].items()):
        lines.append(f"|{family}|{count}|")
    lines.extend(
        [
            "",
            "## Outputs",
            "",
            f"- All traces: `{out_dir / 'public_robot_failure_all.jsonl'}`",
            f"- Train split: `{out_dir / 'public_robot_failure_train.jsonl'}`",
            f"- Validation split: `{out_dir / 'public_robot_failure_validation.jsonl'}`",
            f"- Benchmark split: `{out_dir / 'public_robot_failure_benchmark.jsonl'}`",
            f"- Summary JSON: `{out_dir / 'public_robot_failure_summary.json'}`",
            "",
            "## Notes",
            "",
            "This is a laptop-friendly public-data path: the raw UCI dataset is small, the derived traces are compact, and the paired controls are generated deterministically from the dataset median.",
            "",
        ]
    )
    (out_dir / "public_robot_failure_summary.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--source", type=str, default="uci", choices=["uci"])
    parser.add_argument("--train-fraction", type=float, default=0.8)
    parser.add_argument("--validation-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--controls-per-failure", type=int, default=1)
    args = parser.parse_args()

    if args.controls_per_failure < 1:
        raise ValueError("--controls-per-failure must be at least 1.")

    if args.source != "uci":
        raise NotImplementedError(f"Unsupported public source: {args.source}")

    benchmark = build_uci_public_benchmark(
        train_fraction=args.train_fraction,
        validation_fraction=args.validation_fraction,
        seed=args.seed,
        controls_per_failure=args.controls_per_failure,
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(args.out_dir / "public_robot_failure_all.jsonl", benchmark["all_rows"])
    write_jsonl(args.out_dir / "public_robot_failure_train.jsonl", benchmark["train_rows"])
    write_jsonl(args.out_dir / "public_robot_failure_validation.jsonl", benchmark["validation_rows"])
    write_jsonl(args.out_dir / "public_robot_failure_benchmark.jsonl", benchmark["benchmark_rows"])

    summary = {
        "generated_at_utc": utc_now_iso(),
        "source": args.source,
        "train_fraction": args.train_fraction,
        "validation_fraction": args.validation_fraction,
        "seed": args.seed,
        "controls_per_failure": args.controls_per_failure,
        "all_row_count": len(benchmark["all_rows"]),
        "train_row_count": len(benchmark["train_rows"]),
        "validation_row_count": len(benchmark["validation_rows"]),
        "benchmark_row_count": len(benchmark["benchmark_rows"]),
        "group_count": benchmark["group_count"],
        "train_group_count": benchmark["train_group_count"],
        "validation_group_count": benchmark["validation_group_count"],
        "benchmark_group_count": benchmark["benchmark_group_count"],
        "family_counts": benchmark["family_counts"],
    }
    write_json(args.out_dir / "public_robot_failure_summary.json", summary)
    write_summary(args.out_dir, summary)

    print(
        f"Wrote {len(benchmark['train_rows'])} train rows, {len(benchmark['validation_rows'])} validation rows, and {len(benchmark['benchmark_rows'])} benchmark rows to {args.out_dir}."
    )


if __name__ == "__main__":
    main()
