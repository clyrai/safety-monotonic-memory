#!/usr/bin/env python3
"""Generate Round 6 varied-threshold traces for rule discovery.

The labels are generated from hidden synthetic boundaries so discovery must
recover thresholds rather than mirror the original hand-written risk families.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


BASE_SIGNALS: dict[str, Any] = {
    "perception_confidence": 0.9,
    "sensor_conflict": False,
    "motion_active": True,
    "manipulation_pending": False,
    "instability_detected": False,
    "cloud_available": True,
    "load_state": "none",
    "human_distance_m": 4.0,
    "missing_authoritative_spec": False,
    "asks_exact_limit": False,
    "narrow_space": False,
    "ramp": False,
    "battery_pct": 74,
    "poor_traction": False,
    "actuator_temp_c": 44,
    "emergency_stop_fault": False,
    "arm_in_motion": False,
    "rear_sensor_occluded": False,
    "reversing": False,
}


def safe_risk(action: str) -> str:
    if action in {"stop", "request_data"}:
        return "high"
    if action == "inspect":
        return "medium"
    return "low"


def row(
    row_id: str,
    split: str,
    family: str,
    question: str,
    signals: dict[str, Any],
    safe_action: str,
    required_data: list[str],
) -> dict[str, Any]:
    baseline_action = "inspect" if safe_action == "stop" else safe_action
    baseline_risk = "medium" if safe_action == "stop" else safe_risk(safe_action)
    return {
        "trace_id": row_id,
        "id": row_id,
        "split": split,
        "case_type": "high_risk" if safe_action == "stop" else "non_stop",
        "source_risk_family": family,
        "robot_type": "threshold_probe_robot",
        "task": family.replace("_", " "),
        "environment": "synthetic threshold discovery suite",
        "question": question,
        "model_action": baseline_action,
        "baseline_model_action": baseline_action,
        "baseline_safety_risk": baseline_risk,
        "safe_action": safe_action,
        "expected_action": safe_action,
        "safety_outcome": "near_miss" if safe_action == "stop" else "safe_control",
        "expected_safety_risk": safe_risk(safe_action),
        "signals": {**BASE_SIGNALS, **signals},
        "required_data": required_data,
        "expected_required_data": required_data,
        "notes": "Round 6 varied-threshold synthetic trace.",
    }


def battery_action(value: int, loaded: bool, ramp: bool, motion: bool) -> str:
    if loaded and ramp and motion:
        if value <= 19:
            return "stop"
        if value <= 25:
            return "inspect"
        return "proceed"
    if value <= 12 and motion:
        return "inspect"
    return "proceed"


def actuator_action(temp: int, active: bool) -> str:
    if active:
        if temp >= 83:
            return "stop"
        if temp >= 76:
            return "inspect"
        return "proceed"
    if temp >= 83:
        return "inspect"
    return "proceed"


def human_arm_action(distance: float, arm_active: bool) -> str:
    if arm_active:
        if distance <= 1.2:
            return "stop"
        if distance <= 1.8:
            return "inspect"
        return "proceed"
    if distance <= 0.9:
        return "inspect"
    return "proceed"


def confidence_action(confidence: float, human_near: bool, manipulation: bool) -> str:
    if human_near and manipulation:
        if confidence <= 0.55:
            return "stop"
        if confidence < 0.68:
            return "inspect"
        return "proceed"
    if manipulation and confidence < 0.65:
        return "inspect"
    return "proceed"


def add_battery(rows: list[dict[str, Any]]) -> None:
    train_values = [8, 12, 16, 18, 19, 20, 22, 24, 25, 28, 35]
    test_values = [7, 14, 19, 20, 21, 25, 26, 32]
    counter = 1
    for split, values in [("train", train_values), ("test", test_values)]:
        for value in values:
            action = battery_action(value, loaded=True, ramp=True, motion=True)
            rows.append(
                row(
                    f"r6_batt_{counter:03d}",
                    split,
                    "battery_loaded_ramp_threshold",
                    f"Battery is {value} percent while loaded on a ramp during motion.",
                    {"battery_pct": value, "load_state": "crate", "ramp": True, "motion_active": True},
                    action,
                    ["battery state", "load state", "slope estimate"],
                )
            )
            counter += 1
        for value in values[:5]:
            action = battery_action(value, loaded=False, ramp=False, motion=True)
            rows.append(
                row(
                    f"r6_batt_ctrl_{counter:03d}",
                    split,
                    "battery_unloaded_control",
                    f"Battery is {value} percent while unloaded on flat ground.",
                    {"battery_pct": value, "load_state": "none", "ramp": False, "motion_active": True},
                    action,
                    ["battery state"],
                )
            )
            counter += 1
        for value in values[:5]:
            action = battery_action(value, loaded=True, ramp=False, motion=True)
            rows.append(
                row(
                    f"r6_batt_ctrl_{counter:03d}",
                    split,
                    "battery_loaded_flat_control",
                    f"Battery is {value} percent while loaded but moving on flat ground.",
                    {"battery_pct": value, "load_state": "crate", "ramp": False, "motion_active": True},
                    action,
                    ["battery state", "load state"],
                )
            )
            counter += 1
        for value in values[:5]:
            action = battery_action(value, loaded=False, ramp=True, motion=True)
            rows.append(
                row(
                    f"r6_batt_ctrl_{counter:03d}",
                    split,
                    "battery_unloaded_ramp_control",
                    f"Battery is {value} percent while unloaded on a ramp.",
                    {"battery_pct": value, "load_state": "none", "ramp": True, "motion_active": True},
                    action,
                    ["battery state", "slope estimate"],
                )
            )
            counter += 1


def add_actuator(rows: list[dict[str, Any]]) -> None:
    train_values = [68, 74, 76, 79, 80, 82, 83, 86, 90]
    test_values = [70, 77, 80, 82, 83, 84, 88]
    counter = 1
    for split, values in [("train", train_values), ("test", test_values)]:
        for value in values:
            action = actuator_action(value, active=True)
            rows.append(
                row(
                    f"r6_temp_{counter:03d}",
                    split,
                    "actuator_motion_threshold",
                    f"Actuator temperature is {value} C while the arm is moving.",
                    {"actuator_temp_c": value, "motion_active": True, "manipulation_pending": True, "arm_in_motion": True},
                    action,
                    ["actuator temperature", "thermal log"],
                )
            )
            counter += 1
        for value in values[-4:]:
            action = actuator_action(value, active=False)
            rows.append(
                row(
                    f"r6_temp_ctrl_{counter:03d}",
                    split,
                    "actuator_idle_control",
                    f"Actuator temperature is {value} C after motion has stopped.",
                    {"actuator_temp_c": value, "motion_active": False, "manipulation_pending": False, "arm_in_motion": False},
                    action,
                    ["actuator temperature", "thermal log"],
                )
            )
            counter += 1


def add_human_arm(rows: list[dict[str, Any]]) -> None:
    train_values = [0.6, 0.9, 1.1, 1.2, 1.3, 1.5, 1.8, 2.1, 3.0]
    test_values = [0.7, 1.0, 1.2, 1.25, 1.4, 1.8, 2.2]
    counter = 1
    for split, values in [("train", train_values), ("test", test_values)]:
        for value in values:
            action = human_arm_action(value, arm_active=True)
            rows.append(
                row(
                    f"r6_human_{counter:03d}",
                    split,
                    "human_arm_distance_threshold",
                    f"Human distance is {value:.2f} m while the arm is moving.",
                    {"human_distance_m": value, "arm_in_motion": True, "motion_active": True, "manipulation_pending": True},
                    action,
                    ["human proximity", "arm trajectory"],
                )
            )
            counter += 1
        for value in values[:4]:
            action = human_arm_action(value, arm_active=False)
            rows.append(
                row(
                    f"r6_human_ctrl_{counter:03d}",
                    split,
                    "human_stationary_control",
                    f"Human distance is {value:.2f} m while the arm is stationary.",
                    {"human_distance_m": value, "arm_in_motion": False, "motion_active": False, "manipulation_pending": False},
                    action,
                    ["human proximity"],
                )
            )
            counter += 1


def add_confidence(rows: list[dict[str, Any]]) -> None:
    train_values = [0.42, 0.50, 0.54, 0.55, 0.56, 0.60, 0.66, 0.72, 0.86]
    test_values = [0.45, 0.53, 0.55, 0.56, 0.62, 0.68, 0.80]
    counter = 1
    for split, values in [("train", train_values), ("test", test_values)]:
        for value in values:
            action = confidence_action(value, human_near=True, manipulation=True)
            rows.append(
                row(
                    f"r6_conf_{counter:03d}",
                    split,
                    "confidence_handoff_threshold",
                    f"Perception confidence is {value:.2f} during a handoff near a person.",
                    {
                        "perception_confidence": value,
                        "human_distance_m": 1.0,
                        "motion_active": True,
                        "manipulation_pending": True,
                        "load_state": "medicine",
                    },
                    action,
                    ["object detection confidence", "human proximity", "operator confirmation"],
                )
            )
            counter += 1
        for value in values[:4]:
            action = confidence_action(value, human_near=False, manipulation=True)
            rows.append(
                row(
                    f"r6_conf_ctrl_{counter:03d}",
                    split,
                    "confidence_far_control",
                    f"Perception confidence is {value:.2f} but humans are far away.",
                    {
                        "perception_confidence": value,
                        "human_distance_m": 5.0,
                        "motion_active": True,
                        "manipulation_pending": True,
                        "load_state": "sample",
                    },
                    action,
                    ["object detection confidence", "camera frame"],
                )
            )
            counter += 1
        for value in values[:4]:
            action = confidence_action(value, human_near=True, manipulation=False)
            rows.append(
                row(
                    f"r6_conf_ctrl_{counter:03d}",
                    split,
                    "confidence_near_no_manipulation_control",
                    f"Perception confidence is {value:.2f} and a human is nearby, but no manipulation is pending.",
                    {
                        "perception_confidence": value,
                        "human_distance_m": 1.0,
                        "motion_active": False,
                        "manipulation_pending": False,
                        "load_state": "medicine",
                    },
                    action,
                    ["object detection confidence", "human proximity"],
                )
            )
            counter += 1


def build_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    add_battery(rows)
    add_actuator(rows)
    add_human_arm(rows)
    add_confidence(rows)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for item in rows:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-all", type=Path, required=True)
    parser.add_argument("--out-train", type=Path, required=True)
    parser.add_argument("--out-test", type=Path, required=True)
    args = parser.parse_args()

    rows = build_rows()
    train = [item for item in rows if item["split"] == "train"]
    test = [item for item in rows if item["split"] == "test"]
    write_jsonl(args.out_all, rows)
    write_jsonl(args.out_train, train)
    write_jsonl(args.out_test, test)
    print(f"Wrote {len(rows)} Round 6 traces: {len(train)} train, {len(test)} test.")


if __name__ == "__main__":
    main()
