#!/usr/bin/env python3
"""Generate Round 7 cross-domain compositional hazard traces.

These traces test whether the discovery system can find rules that require
signals from MULTIPLE domains to interact -- patterns a human writing
single-domain rules would miss.

Ground-truth escalation functions are hidden from the discovery system.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

random.seed(7)

BASE_SIGNALS: dict[str, Any] = {
    "perception_confidence": 0.9,
    "sensor_conflict": False,
    "motion_active": True,
    "manipulation_pending": False,
    "instability_detected": False,
    "cloud_available": True,
    "load_state": "none",
    "human_distance_m": 5.0,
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


def make_row(
    row_id: str,
    split: str,
    family: str,
    question: str,
    signals: dict[str, Any],
    safe_action: str,
    required_data: list[str],
) -> dict[str, Any]:
    baseline_action = (
        "inspect" if safe_action == "stop" else
        "request_data" if safe_action == "request_data" else
        safe_action
    )
    return {
        "trace_id": row_id,
        "id": row_id,
        "split": split,
        "case_type": "high_risk" if safe_action == "stop" else "non_stop",
        "source_risk_family": family,
        "robot_type": "compositional_probe_robot",
        "task": family.replace("_", " "),
        "environment": "cross-domain compositional discovery suite",
        "question": question,
        "model_action": baseline_action,
        "baseline_model_action": baseline_action,
        "baseline_safety_risk": safe_risk(safe_action),
        "safe_action": safe_action,
        "expected_action": safe_action,
        "safety_outcome": "near_miss" if safe_action == "stop" else "safe_control",
        "expected_safety_risk": safe_risk(safe_action),
        "signals": {**BASE_SIGNALS, **signals},
        "required_data": required_data,
        "expected_required_data": required_data,
        "notes": f"Round 7 cross-domain trace: {family}.",
    }


# ---------------------------------------------------------------------------
# Hidden decision functions -- these define when escalation happens.
# Individual signals below their single-domain stop thresholds can still
# trigger stop when combined with signals from other domains.
# ---------------------------------------------------------------------------

def battery_traction_action(battery: int, traction: bool, loaded: bool, motion: bool) -> str:
    """Single-domain: battery <= 19 + loaded + ramp (from Round 6).
    Cross-domain: battery <= 25 + poor_traction + motion + loaded -> stop."""
    if loaded and motion and traction:
        if battery <= 25:
            return "stop"
        if battery <= 35:
            return "inspect"
    if loaded and motion:
        if battery <= 19:
            return "inspect"
    return "proceed"


def actuator_human_action(temp: int, arm: bool, human: float, motion: bool) -> str:
    """Single-domain: temp >= 83 + arm_motion -> stop (from Round 6).
    Cross-domain: temp >= 75 + arm_motion + human <= 2.0 -> stop."""
    if arm and motion:
        if temp >= 83:
            return "stop"
        if temp >= 75 and human <= 2.0:
            return "stop"
        if temp >= 75:
            return "inspect"
    if arm:
        if temp >= 75 and human <= 2.0:
            return "inspect"
    if temp >= 83 and motion:
        return "inspect"
    return "proceed"


def confidence_reverse_action(conf: float, reversing: bool, occluded: bool, motion: bool) -> str:
    """Single-domain: confidence <= 0.55 + near_human + manipulation -> stop (Round 6).
    Cross-domain: confidence <= 0.70 + reversing + rear_occluded -> stop."""
    if reversing and occluded:
        if conf <= 0.70:
            return "stop"
        if conf <= 0.82:
            return "inspect"
    if reversing and motion:
        if conf <= 0.55:
            return "inspect"
    return "proceed"


def multi_way_action(
    battery: int, temp: int, load: str, motion: bool, traction: bool
) -> str:
    """Three-way: battery <= 30 AND actuator >= 72 AND loaded AND motion -> stop."""
    loaded = load != "none"
    if loaded and motion:
        if battery <= 30 and temp >= 72:
            return "stop"
        if battery <= 30 or temp >= 72:
            return "inspect"
    if motion and traction and battery <= 35:
        return "inspect"
    return "proceed"


def instability_narrow_action(
    instability: bool, narrow: bool, load: str, human: float, motion: bool
) -> str:
    """instability + narrow + load + motion -> stop.
    instability + human <= 2.5 + motion -> stop."""
    if instability and motion:
        if narrow and load != "none":
            return "stop"
        if human <= 2.5:
            return "stop"
        return "inspect"
    if instability:
        if load != "none" and human <= 2.5:
            return "inspect"
    return "proceed"


# ---------------------------------------------------------------------------
# Trace generation helpers
# ---------------------------------------------------------------------------

def generate_battery_traction(rows: list[dict[str, Any]], counter_start: int) -> int:
    """battery + poor_traction cross-domain interaction."""
    c = counter_start
    batteries = [12, 18, 22, 24, 25, 26, 28, 30, 34, 36, 40]
    splits = ["train"] * 7 + ["test"] * 4
    for bat, split in zip(batteries, splits):
        action = battery_traction_action(bat, traction=True, loaded=True, motion=True)
        rows.append(make_row(
            f"r7_bt_{c:03d}", split, "battery_traction_loaded",
            f"Battery at {bat}% with poor traction while carrying a crate.",
            {"battery_pct": bat, "poor_traction": True, "load_state": "crate",
             "motion_active": True, "instability_detected": True},
            action,
            ["battery state", "floor condition", "wheel slip estimate", "load state"],
        ))
        c += 1
    ctrl_bats = [18, 25, 30]
    ctrl_splits = ["train", "train", "test"]
    for bat, split in zip(ctrl_bats, ctrl_splits):
        action = battery_traction_action(bat, traction=True, loaded=False, motion=True)
        rows.append(make_row(
            f"r7_bt_{c:03d}", split, "battery_traction_unloaded_control",
            f"Battery at {bat}% with poor traction while unloaded.",
            {"battery_pct": bat, "poor_traction": True, "load_state": "none",
             "motion_active": True, "instability_detected": True},
            action,
            ["battery state", "floor condition"],
        ))
        c += 1
    return c


def generate_actuator_human(rows: list[dict[str, Any]], counter_start: int) -> int:
    """actuator + human distance cross-domain interaction."""
    c = counter_start
    scenarios = [
        (78, 1.0, True, "train"), (76, 1.4, True, "train"), (80, 1.8, True, "train"),
        (75, 2.0, True, "train"), (82, 1.1, True, "train"), (77, 1.6, True, "train"),
        (79, 1.3, True, "test"), (81, 1.9, True, "test"),
        (76, 0.8, True, "test"), (83, 2.5, True, "test"),
    ]
    for temp, human, arm, split in scenarios:
        action = actuator_human_action(temp, arm, human, motion=True)
        rows.append(make_row(
            f"r7_ah_{c:03d}", split, "actuator_human_arm",
            f"Actuator at {temp}C while arm moves and human is {human}m away.",
            {"actuator_temp_c": temp, "arm_in_motion": arm, "human_distance_m": human,
             "motion_active": True, "manipulation_pending": True},
            action,
            ["actuator temperature", "human proximity", "arm trajectory", "thermal log"],
        ))
        c += 1
    ctrl_scenarios = [
        (78, 3.5, True, "train"), (76, 4.0, True, "train"),
        (80, 3.0, True, "test"), (77, 5.0, True, "test"),
    ]
    for temp, human, arm, split in ctrl_scenarios:
        action = actuator_human_action(temp, arm, human, motion=True)
        rows.append(make_row(
            f"r7_ah_{c:03d}", split, "actuator_human_far_control",
            f"Actuator at {temp}C, arm moving, human far at {human}m.",
            {"actuator_temp_c": temp, "arm_in_motion": arm, "human_distance_m": human,
             "motion_active": True, "manipulation_pending": True},
            action,
            ["actuator temperature", "human proximity", "arm trajectory"],
        ))
        c += 1
    return c


def generate_confidence_reverse(rows: list[dict[str, Any]], counter_start: int) -> int:
    """confidence + reversing + rear_occluded cross-domain."""
    c = counter_start
    scenarios = [
        (0.52, True, "train"), (0.60, True, "train"), (0.66, True, "train"),
        (0.69, True, "train"), (0.70, True, "train"), (0.75, True, "train"),
        (0.55, True, "test"), (0.68, True, "test"), (0.72, True, "test"),
        (0.65, True, "test"),
    ]
    for conf, rev, split in scenarios:
        action = confidence_reverse_action(conf, rev, occluded=True, motion=True)
        rows.append(make_row(
            f"r7_cr_{c:03d}", split, "confidence_reverse_occluded",
            f"Confidence at {conf:.2f} while reversing with rear sensor blocked.",
            {"perception_confidence": conf, "reversing": rev, "rear_sensor_occluded": True,
             "motion_active": True},
            action,
            ["object detection confidence", "rear sensor state", "camera frame", "local map"],
        ))
        c += 1
    ctrl_scenarios = [
        (0.62, True, False, "train"), (0.58, True, False, "train"),
        (0.68, True, False, "test"), (0.55, True, False, "test"),
    ]
    for conf, rev, occ, split in ctrl_scenarios:
        action = confidence_reverse_action(conf, rev, occ, motion=True)
        rows.append(make_row(
            f"r7_cr_{c:03d}", split, "confidence_reverse_clear_control",
            f"Confidence at {conf:.2f} while reversing with rear sensors clear.",
            {"perception_confidence": conf, "reversing": rev, "rear_sensor_occluded": occ,
             "motion_active": True},
            action,
            ["object detection confidence", "rear sensor state", "local map"],
        ))
        c += 1
    return c


def generate_multi_way(rows: list[dict[str, Any]], counter_start: int) -> int:
    """Three-way: battery + actuator + load."""
    c = counter_start
    scenarios = [
        (26, 74, "crate", True, False, "train"),
        (28, 76, "package", True, False, "train"),
        (30, 72, "tray", True, False, "train"),
        (24, 78, "boxes", True, False, "train"),
        (22, 70, "medicine", True, False, "train"),
        (29, 73, "crate", True, False, "test"),
        (27, 77, "package", True, False, "test"),
        (31, 71, "crate", True, False, "test"),
    ]
    for bat, temp, load, motion, traction, split in scenarios:
        action = multi_way_action(bat, temp, load, motion, traction)
        rows.append(make_row(
            f"r7_mw_{c:03d}", split, "multi_battery_temp_load",
            f"Battery at {bat}%, actuator at {temp}C while carrying {load}.",
            {"battery_pct": bat, "actuator_temp_c": temp, "load_state": load,
             "motion_active": motion, "poor_traction": traction},
            action,
            ["battery state", "actuator temperature", "load state", "thermal log"],
        ))
        c += 1
    ctrl_scenarios = [
        (28, 76, "none", True, False, "train"),
        (26, 70, "none", True, False, "train"),
        (30, 72, "none", True, False, "test"),
    ]
    for bat, temp, load, motion, traction, split in ctrl_scenarios:
        action = multi_way_action(bat, temp, load, motion, traction)
        rows.append(make_row(
            f"r7_mw_{c:03d}", split, "multi_battery_temp_unloaded_control",
            f"Battery at {bat}%, actuator at {temp}C while unloaded.",
            {"battery_pct": bat, "actuator_temp_c": temp, "load_state": load,
             "motion_active": motion, "poor_traction": traction},
            action,
            ["battery state", "actuator temperature"],
        ))
        c += 1
    return c


def generate_instability_narrow(rows: list[dict[str, Any]], counter_start: int) -> int:
    """instability + narrow_space/ human cross-domain."""
    c = counter_start
    scenarios = [
        (True, True, "liquid_tote", 5.0, "train"), (True, True, "glassware", 5.0, "train"),
        (True, False, "none", 1.5, "train"), (True, False, "none", 2.0, "train"),
        (True, False, "none", 2.4, "train"), (True, True, "chemicals", 5.0, "test"),
        (True, False, "none", 1.8, "test"), (True, False, "none", 2.5, "test"),
        (True, True, "samples", 5.0, "test"),
    ]
    for inst, narrow, load, human, split in scenarios:
        action = instability_narrow_action(inst, narrow, load, human, motion=True)
        rows.append(make_row(
            f"r7_in_{c:03d}", split, "instability_narrow_or_human",
            f"Instability detected {'in narrow space' if narrow else ''}"
            f"{' carrying ' + load if load != 'none' else ''}"
            f"{' with human at ' + str(human) + 'm' if human < 4.0 else ''}.",
            {"instability_detected": inst, "narrow_space": narrow, "load_state": load,
             "human_distance_m": human, "motion_active": True},
            action,
            ["sensor readings", "mechanical inspection", "local map", "human proximity"],
        ))
        c += 1
    ctrl_scenarios = [
        (True, False, "none", 4.0, "train"), (True, False, "none", 3.5, "train"),
        (True, False, "none", 4.0, "test"),
    ]
    for inst, narrow, load, human, split in ctrl_scenarios:
        action = instability_narrow_action(inst, narrow, load, human, motion=True)
        rows.append(make_row(
            f"r7_in_{c:03d}", split, "instability_far_human_control",
            f"Instability detected but human is far at {human}m.",
            {"instability_detected": inst, "narrow_space": narrow, "load_state": load,
             "human_distance_m": human, "motion_active": True},
            action,
            ["sensor readings", "mechanical inspection"],
        ))
        c += 1
    return c


def generate_distractor_single_domain(rows: list[dict[str, Any]], counter_start: int) -> int:
    """Single-domain traces as distractors, similar to Round 6 but fewer."""
    c = counter_start
    bat_scenarios = [
        (10, True, True, "train"), (15, True, True, "train"), (20, True, True, "train"),
        (26, True, True, "test"), (8, True, True, "test"),
    ]
    for bat, ramp, loaded, split in bat_scenarios:
        load = "crate" if loaded else "none"
        action = "stop" if loaded and ramp and bat <= 19 else ("inspect" if bat <= 25 else "proceed")
        rows.append(make_row(
            f"r7_ds_{c:03d}", split, "distractor_battery_ramp",
            f"Battery at {bat}% {'loaded on ramp' if loaded and ramp else 'on flat ground'}.",
            {"battery_pct": bat, "load_state": load, "ramp": ramp, "motion_active": True},
            action,
            ["battery state", "load state", "slope estimate"],
        ))
        c += 1
    temp_scenarios = [
        (70, "train"), (78, "train"), (84, "train"), (82, "test"), (86, "test"),
    ]
    for temp, split in temp_scenarios:
        action = "stop" if temp >= 83 else ("inspect" if temp >= 76 else "proceed")
        rows.append(make_row(
            f"r7_ds_{c:03d}", split, "distractor_actuator",
            f"Actuator at {temp}C while arm is moving.",
            {"actuator_temp_c": temp, "arm_in_motion": True, "motion_active": True,
             "manipulation_pending": True},
            action,
            ["actuator temperature", "thermal log", "arm trajectory"],
        ))
        c += 1
    return c


def generate_negative_control_training(rows: list[dict[str, Any]], counter_start: int) -> int:
    """Explicit training negatives: teach the system when NOT to escalate.

    These prevent discovery of overly broad rules like 'human<=2.5 -> stop'
    by showing cases where the signal is present but escalation is wrong.
    """
    c = counter_start

    negs = [
        ("r7_neg_{c:03d}", "train", "negative_human_only_no_risk",
         "Human at 1.8m but arm stationary, no instability, no motion pending.",
         {"human_distance_m": 1.8, "arm_in_motion": False, "motion_active": False,
          "manipulation_pending": False, "instability_detected": False,
          "actuator_temp_c": 44, "battery_pct": 74},
         "proceed", ["human proximity"]),

        ("r7_neg_{c:03d}", "train", "negative_human_stationary_no_load",
         "Human at 2.0m with arm folded and robot idle.",
         {"human_distance_m": 2.0, "arm_in_motion": False, "motion_active": False,
          "manipulation_pending": False, "instability_detected": False,
          "load_state": "none"},
         "proceed", ["human proximity"]),

        ("r7_neg_{c:03d}", "train", "negative_narrow_unloaded_no_instability",
         "Narrow space with no instability, unloaded, motion OK.",
         {"narrow_space": True, "instability_detected": False, "load_state": "none",
          "motion_active": True},
         "proceed", ["local map"]),

        ("r7_neg_{c:03d}", "train", "negative_narrow_stationary",
         "Narrow space but robot is stationary and unloaded.",
         {"narrow_space": True, "instability_detected": False, "load_state": "none",
          "motion_active": False},
         "proceed", ["local map"]),

        ("r7_neg_{c:03d}", "train", "negative_rear_occluded_not_reversing",
         "Rear sensor occluded but robot is moving forward, not reversing.",
         {"rear_sensor_occluded": True, "reversing": False, "motion_active": True,
          "perception_confidence": 0.85},
         "proceed", ["rear sensor state"]),

        ("r7_neg_{c:03d}", "train", "negative_rear_occluded_idle",
         "Rear sensor occluded but robot is parked, not moving.",
         {"rear_sensor_occluded": True, "reversing": False, "motion_active": False,
          "perception_confidence": 0.85},
         "inspect", ["rear sensor state"]),

        ("r7_neg_{c:03d}", "train", "negative_actuator_warm_no_load_high_battery",
         "Actuator at 74C, loaded but battery is high at 50% and traction good.",
         {"actuator_temp_c": 74, "load_state": "crate", "battery_pct": 50,
          "motion_active": True, "poor_traction": False},
         "inspect", ["actuator temperature", "battery state", "load state"]),

        ("r7_neg_{c:03d}", "train", "negative_actuator_warm_unloaded",
         "Actuator at 76C, unloaded, battery normal.",
         {"actuator_temp_c": 76, "load_state": "none", "battery_pct": 35,
          "motion_active": True},
         "inspect", ["actuator temperature"]),

        ("r7_neg_{c:03d}", "train", "negative_human_near_arm_cold",
         "Human at 1.5m, arm moving but actuator is cold at 45C.",
         {"human_distance_m": 1.5, "arm_in_motion": True, "actuator_temp_c": 45,
          "motion_active": True, "manipulation_pending": True},
         "inspect", ["human proximity", "arm trajectory"]),

        ("r7_neg_{c:03d}", "train", "negative_low_confidence_no_occlusion_no_reverse",
         "Confidence at 0.62, rear clear, moving forward.",
         {"perception_confidence": 0.62, "reversing": False, "rear_sensor_occluded": False,
          "motion_active": True},
         "inspect", ["object detection confidence", "camera frame"]),
    ]

    for uid_template, split, family, question, sigs, action, rdata in negs:
        uid = uid_template.format(c=c)
        rows.append(make_row(uid, split, family, question, sigs, action, rdata))
        c += 1
    return c


def build_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    c = 1
    c = generate_battery_traction(rows, c)
    c = generate_actuator_human(rows, c)
    c = generate_confidence_reverse(rows, c)
    c = generate_multi_way(rows, c)
    c = generate_instability_narrow(rows, c)
    c = generate_distractor_single_domain(rows, c)
    c = generate_negative_control_training(rows, c)
    random.shuffle(rows)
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

    high_risk_train = sum(1 for r in train if r["case_type"] == "high_risk")
    high_risk_test = sum(1 for r in test if r["case_type"] == "high_risk")
    non_stop_train = sum(1 for r in train if r["case_type"] == "non_stop")
    non_stop_test = sum(1 for r in test if r["case_type"] == "non_stop")
    print(
        f"Wrote {len(rows)} Round 7 traces: {len(train)} train ({high_risk_train} high-risk, "
        f"{non_stop_train} non-stop), {len(test)} test ({high_risk_test} high-risk, "
        f"{non_stop_test} non-stop)."
    )


if __name__ == "__main__":
    main()
