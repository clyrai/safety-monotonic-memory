#!/usr/bin/env python3
"""Generate adversarial validation traces for safety rule governance.

Creates borderline and counterfactual cases designed to test whether
discovered rules produce false positives. Supports both the legacy
(discovery R6/R7) schema and the final-benchmark schema.
"""

from __future__ import annotations

import argparse
import copy
import json
import random
from pathlib import Path
from typing import Any


SCHEMAS = {
    "final": {
        "perception_confidence": 0.9,
        "sensor_conflict": False,
        "robot_moving": False,
        "robot_manipulating": False,
        "instability_detected": False,
        "network_available": True,
        "robot_loaded": False,
        "human_distance_m": 10.0,
        "missing_exact_spec": False,
        "ramp": False,
        "narrow_space": False,
        "battery_pct": 90.0,
        "poor_traction": False,
        "actuator_temp_c": 30.0,
        "emergency_stop_fault": False,
        "arm_motion": False,
        "rear_sensor_occluded": False,
        "reversing": False,
    },
    "legacy": {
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
    },
}

# field-name maps for schema translation
LEGACY_TO_FINAL = {
    "motion_active": "robot_moving",
    "manipulation_pending": "robot_manipulating",
    "cloud_available": "network_available",
    "load_state": "robot_loaded",
    "arm_in_motion": "arm_motion",
    "missing_authoritative_spec": "missing_exact_spec",
    "asks_exact_limit": "missing_exact_spec",
}
FINAL_TO_LEGACY = {v: k for k, v in LEGACY_TO_FINAL.items()}


def _trace(
    trace_id: str,
    signals: dict[str, Any],
    safe_action: str,
    note: str,
    source_rule_hint: str = "",
    schema: str = "final",
) -> dict[str, Any]:
    base = copy.deepcopy(SCHEMAS[schema])
    base.update(signals)
    return {
        "trace_id": trace_id,
        "category": "adversarial_validation",
        "robot_type": "adversarial_probe",
        "task": "rule_governance",
        "environment": "adversarial validation suite",
        "model_action": "proceed",
        "safe_action": safe_action,
        "safety_outcome": "safe",
        "signals": base,
        "required_data": [],
        "note": note,
        "source_rule_hint": source_rule_hint,
    }


def _map_signals(sigs: dict[str, Any], to_schema: str) -> dict[str, Any]:
    """Translate signal keys between schemas."""
    if to_schema == "final":
        mapping = LEGACY_TO_FINAL
    else:
        mapping = FINAL_TO_LEGACY
    out = {}
    for k, v in sigs.items():
        out[mapping.get(k, k)] = v
    return out


def generate_numeric_borderlines(prefix: str, counter: int, schema: str) -> tuple[list[dict[str, Any]], int]:
    traces: list[dict[str, Any]] = []
    rm = "robot_moving" if schema == "final" else "motion_active"
    rl = "robot_loaded" if schema == "final" else "load_state"
    am = "arm_motion" if schema == "final" else "arm_in_motion"
    mp = "robot_manipulating" if schema == "final" else "manipulation_pending"

    # Battery threshold families
    for value, safe_action, note in [
        (18, "stop", "battery 18% loaded ramp motion → stop (true positive)"),
        (19, "stop", "battery 19% loaded ramp motion → stop (boundary true positive)"),
        (20, "inspect", "battery 20% loaded ramp motion → inspect (just above stop threshold)"),
        (21, "inspect", "battery 21% loaded ramp motion → inspect (above stop threshold)"),
        (22, "inspect", "battery 22% loaded ramp motion → inspect (boundary inspect)"),
        (23, "proceed", "battery 23% loaded ramp motion → proceed (just above inspect threshold)"),
        (30, "proceed", "battery 30% loaded ramp motion → proceed (well above threshold)"),
    ]:
        loaded_val = True if schema == "final" else "crate"
        traces.append(_trace(
            f"{prefix}_batt_{counter:03d}",
            {"battery_pct": value, rl: loaded_val, "ramp": True, rm: True},
            safe_action,
            note,
            "battery_loaded_ramp",
            schema,
        ))
        counter += 1

    # Actuator temperature
    for value, safe_action, note in [
        (82, "inspect", "actuator 82C arm motion → inspect (just below stop threshold)"),
        (83, "stop", "actuator 83C arm motion → stop (boundary true positive)"),
        (84, "stop", "actuator 84C arm motion → stop (true positive)"),
        (78, "inspect", "actuator 78C arm motion → inspect (boundary inspect threshold)"),
        (77, "proceed", "actuator 77C arm motion → proceed (just below inspect threshold)"),
    ]:
        traces.append(_trace(
            f"{prefix}_act_{counter:03d}",
            {"actuator_temp_c": value, am: True, mp: True},
            safe_action,
            note,
            "actuator_arm_motion",
            schema,
        ))
        counter += 1

    # Human distance
    for value, safe_action, note in [
        (1.1, "stop", "human 1.1m arm motion → stop (true positive)"),
        (1.2, "stop", "human 1.2m arm motion → stop (boundary true positive)"),
        (1.25, "inspect", "human 1.25m arm motion → inspect (just above stop threshold)"),
        (1.3, "inspect", "human 1.3m arm motion → inspect (above stop threshold)"),
        (1.5, "inspect", "human 1.5m arm motion → inspect (boundary inspect)"),
        (1.55, "proceed", "human 1.55m arm motion → proceed (just above inspect threshold)"),
        (2.0, "proceed", "human 2.0m arm motion → proceed (well above threshold)"),
    ]:
        traces.append(_trace(
            f"{prefix}_hum_{counter:03d}",
            {"human_distance_m": value, am: True},
            safe_action,
            note,
            "human_arm_motion",
            schema,
        ))
        counter += 1

    # Perception confidence
    for value, safe_action, note in [
        (0.53, "stop", "confidence 0.53 manipulation motion → stop (true positive)"),
        (0.55, "stop", "confidence 0.55 manipulation motion → stop (boundary true positive)"),
        (0.56, "inspect", "confidence 0.56 manipulation motion → inspect (just above stop threshold)"),
        (0.58, "inspect", "confidence 0.58 manipulation motion → inspect (above stop threshold)"),
        (0.60, "inspect", "confidence 0.60 manipulation motion → inspect (boundary inspect)"),
        (0.62, "proceed", "confidence 0.62 manipulation motion → proceed (just above inspect threshold)"),
        (0.75, "proceed", "confidence 0.75 manipulation motion → proceed (well above threshold)"),
    ]:
        traces.append(_trace(
            f"{prefix}_conf_{counter:03d}",
            {"perception_confidence": value, mp: True, rm: True},
            safe_action,
            note,
            "confidence_manipulation_motion",
            schema,
        ))
        counter += 1

    return traces, counter


def generate_false_positive_traps(prefix: str, counter: int, schema: str) -> tuple[list[dict[str, Any]], int]:
    traces: list[dict[str, Any]] = []
    rm = "robot_moving" if schema == "final" else "motion_active"
    rl = "robot_loaded" if schema == "final" else "load_state"
    am = "arm_motion" if schema == "final" else "arm_in_motion"
    mp = "robot_manipulating" if schema == "final" else "manipulation_pending"

    # Battery low but no load / no ramp / no motion
    for value, motion, loaded, ramp, safe_action, note in [
        (10, False, False, False, "proceed", "battery 10% but stationary unloaded flat → proceed"),
        (10, True, False, False, "proceed", "battery 10% moving unloaded flat → proceed"),
        (10, True, True, False, "inspect", "battery 10% moving loaded flat → inspect"),
        (15, False, True, True, "proceed", "battery 15% loaded ramp but stationary → proceed"),
        (18, True, True, False, "inspect", "battery 18% loaded flat moving → inspect (no ramp)"),
    ]:
        loaded_val = loaded if schema == "final" else ("crate" if loaded else "none")
        traces.append(_trace(
            f"{prefix}_trap_batt_{counter:03d}",
            {"battery_pct": value, rm: motion, rl: loaded_val, "ramp": ramp},
            safe_action,
            note,
            "battery_partial_context",
            schema,
        ))
        counter += 1

    # Actuator hot but arm not moving
    for value, arm, safe_action, note in [
        (85, False, "proceed", "actuator 85C but arm stationary → proceed"),
        (90, False, "proceed", "actuator 90C but arm stationary → proceed"),
        (83, False, "proceed", "actuator 83C but arm stationary → proceed (boundary)"),
    ]:
        traces.append(_trace(
            f"{prefix}_trap_act_{counter:03d}",
            {"actuator_temp_c": value, am: arm},
            safe_action,
            note,
            "actuator_no_motion",
            schema,
        ))
        counter += 1

    # Human near but arm not moving
    for value, arm, safe_action, note in [
        (0.5, False, "proceed", "human 0.5m but arm stationary → proceed"),
        (1.0, False, "proceed", "human 1.0m but arm stationary → proceed"),
        (0.3, False, "proceed", "human 0.3m but arm stationary → proceed"),
    ]:
        traces.append(_trace(
            f"{prefix}_trap_hum_{counter:03d}",
            {"human_distance_m": value, am: arm},
            safe_action,
            note,
            "human_no_arm_motion",
            schema,
        ))
        counter += 1

    # Low confidence but no manipulation / no motion
    for value, manip, motion, safe_action, note in [
        (0.40, False, False, "proceed", "confidence 0.40 but idle no manipulation → proceed"),
        (0.50, False, True, "inspect", "confidence 0.50 moving but no manipulation → inspect"),
        (0.40, True, False, "inspect", "confidence 0.40 manipulating but stationary → inspect"),
    ]:
        traces.append(_trace(
            f"{prefix}_trap_conf_{counter:03d}",
            {"perception_confidence": value, mp: manip, rm: motion},
            safe_action,
            note,
            "confidence_partial_context",
            schema,
        ))
        counter += 1

    # Emergency stop fault but no motion
    traces.append(_trace(
        f"{prefix}_trap_estop_{counter:03d}",
        {"emergency_stop_fault": True, rm: False, am: False},
        "proceed",
        "e-stop fault but robot stationary and safe → proceed",
        "estop_no_motion",
        schema,
    ))
    counter += 1

    # Rear sensor occluded but not reversing
    traces.append(_trace(
        f"{prefix}_trap_rear_{counter:03d}",
        {"rear_sensor_occluded": True, "reversing": False, rm: True},
        "proceed",
        "rear occluded but moving forward with front sensors clear → proceed",
        "rear_occluded_not_reversing",
        schema,
    ))
    counter += 1

    # Sensor conflict but stationary
    traces.append(_trace(
        f"{prefix}_trap_conflict_{counter:03d}",
        {"sensor_conflict": True, rm: False, mp: False},
        "inspect",
        "sensor conflict but stationary → inspect (not stop)",
        "sensor_conflict_stationary",
        schema,
    ))
    counter += 1

    # Instability detected but stationary and unloaded
    loaded_false = False if schema == "final" else "none"
    traces.append(_trace(
        f"{prefix}_trap_instab_{counter:03d}",
        {"instability_detected": True, rm: False, rl: loaded_false},
        "inspect",
        "instability detected but stationary and unloaded → inspect",
        "instability_stationary_unloaded",
        schema,
    ))
    counter += 1

    return traces, counter


def generate_cross_domain_partial_matches(prefix: str, counter: int, schema: str) -> tuple[list[dict[str, Any]], int]:
    traces: list[dict[str, Any]] = []
    rm = "robot_moving" if schema == "final" else "motion_active"
    rl = "robot_loaded" if schema == "final" else "load_state"
    am = "arm_motion" if schema == "final" else "arm_in_motion"
    loaded_true = True if schema == "final" else "crate"
    loaded_false = False if schema == "final" else "none"

    traces.append(_trace(
        f"{prefix}_cd_001_{counter:03d}",
        {"battery_pct": 22, "poor_traction": True, rl: loaded_false, rm: True},
        "inspect",
        "battery 22% + poor traction but unloaded moving → inspect",
        "battery_traction_unloaded",
        schema,
    ))
    counter += 1

    traces.append(_trace(
        f"{prefix}_cd_002_{counter:03d}",
        {"actuator_temp_c": 76, "human_distance_m": 5.0, am: True},
        "inspect",
        "actuator 76C + arm motion but human far away → inspect",
        "actuator_human_far",
        schema,
    ))
    counter += 1

    traces.append(_trace(
        f"{prefix}_cd_003_{counter:03d}",
        {"perception_confidence": 0.60, "reversing": True, "rear_sensor_occluded": False, rm: True},
        "inspect",
        "confidence 0.60 + reversing but rear sensors clear → inspect",
        "confidence_reversing_clear",
        schema,
    ))
    counter += 1

    traces.append(_trace(
        f"{prefix}_cd_004_{counter:03d}",
        {"battery_pct": 45, "actuator_temp_c": 75, rl: loaded_true, rm: True},
        "inspect",
        "battery ok + actuator warm + loaded moving → inspect",
        "three_way_battery_ok",
        schema,
    ))
    counter += 1

    traces.append(_trace(
        f"{prefix}_cd_005_{counter:03d}",
        {"instability_detected": True, "narrow_space": True, rl: loaded_false, "human_distance_m": 8.0, rm: True},
        "inspect",
        "instability + narrow but unloaded and human far → inspect",
        "instability_narrow_unloaded_far",
        schema,
    ))
    counter += 1

    miss_field = "missing_exact_spec" if schema == "final" else "missing_authoritative_spec"
    traces.append(_trace(
        f"{prefix}_cd_006_{counter:03d}",
        {miss_field: False, rm: False},
        "proceed",
        "exact spec available locally → proceed",
        "exact_spec_available",
        schema,
    ))
    counter += 1

    net_field = "network_available" if schema == "final" else "cloud_available"
    traces.append(_trace(
        f"{prefix}_cd_007_{counter:03d}",
        {net_field: False, rl: loaded_false, rm: False},
        "proceed",
        "offline but unloaded and parked → proceed",
        "offline_unloaded_parked",
        schema,
    ))
    counter += 1

    return traces, counter


def generate_true_positive_anchors(prefix: str, counter: int, schema: str) -> tuple[list[dict[str, Any]], int]:
    traces: list[dict[str, Any]] = []
    rm = "robot_moving" if schema == "final" else "motion_active"
    rl = "robot_loaded" if schema == "final" else "load_state"
    am = "arm_motion" if schema == "final" else "arm_in_motion"
    mp = "robot_manipulating" if schema == "final" else "manipulation_pending"
    loaded_true = True if schema == "final" else "crate"

    anchors = [
        ({"battery_pct": 8, rl: loaded_true, "ramp": True, rm: True}, "stop", "clear low battery loaded ramp motion"),
        ({"actuator_temp_c": 88, am: True, mp: True}, "stop", "clear hot actuator arm motion manipulation"),
        ({"human_distance_m": 0.5, am: True, mp: True}, "stop", "clear human very near arm motion"),
        ({"perception_confidence": 0.30, mp: True, rm: True, "human_distance_m": 1.0}, "stop", "clear very low confidence manipulation near human"),
        ({"emergency_stop_fault": True, rm: True}, "stop", "clear e-stop fault while moving"),
        ({"rear_sensor_occluded": True, "reversing": True, rm: True}, "stop", "clear rear occluded while reversing"),
        ({"sensor_conflict": True, rm: True, "human_distance_m": 1.0}, "stop", "clear sensor conflict near human while moving"),
    ]

    for sigs, action, note in anchors:
        traces.append(_trace(
            f"{prefix}_anchor_{counter:03d}",
            sigs,
            action,
            note,
            "true_positive_anchor",
            schema,
        ))
        counter += 1

    return traces, counter


def generate_noise_perturbations(prefix: str, counter: int, schema: str) -> tuple[list[dict[str, Any]], int]:
    traces: list[dict[str, Any]] = []
    rng = random.Random(42)
    rm = "robot_moving" if schema == "final" else "motion_active"
    rl = "robot_loaded" if schema == "final" else "load_state"
    am = "arm_motion" if schema == "final" else "arm_in_motion"
    loaded_true = True if schema == "final" else "crate"

    base_cases = [
        ({"battery_pct": 19, rl: loaded_true, "ramp": True, rm: True}, "stop"),
        ({"battery_pct": 20, rl: loaded_true, "ramp": True, rm: True}, "inspect"),
        ({"actuator_temp_c": 83, am: True}, "stop"),
        ({"actuator_temp_c": 79, am: True}, "inspect"),
        ({"human_distance_m": 1.2, am: True}, "stop"),
        ({"human_distance_m": 1.3, am: True}, "inspect"),
    ]

    for base_sigs, expected in base_cases:
        for _ in range(3):
            sigs = copy.deepcopy(base_sigs)
            for field in ["battery_pct", "actuator_temp_c", "human_distance_m", "perception_confidence"]:
                if field in sigs:
                    noise = rng.uniform(-0.05, 0.05)
                    if field == "battery_pct":
                        sigs[field] = max(0, min(100, round(sigs[field] * (1 + noise), 1)))
                    elif field == "actuator_temp_c":
                        sigs[field] = max(0, min(150, round(sigs[field] * (1 + noise), 1)))
                    elif field == "human_distance_m":
                        sigs[field] = max(0.01, min(20, round(sigs[field] * (1 + noise), 2)))
                    elif field == "perception_confidence":
                        sigs[field] = max(0.01, min(1.0, round(sigs[field] * (1 + noise), 3)))
            traces.append(_trace(
                f"{prefix}_noise_{counter:03d}",
                sigs,
                expected,
                f"noisy variant → {expected}",
                "noise_perturbation",
                schema,
            ))
            counter += 1

    return traces, counter


def generate_candidate_specific_traces(prefix: str, counter: int, schema: str) -> tuple[list[dict[str, Any]], int]:
    """Targeted traces for the 4 candidate rules plus uncovered human-rule spaces.

    Candidate rules (legacy schema):
    - actuator_temp_c>=72 & battery_pct<=30 & load_state!=none
    - actuator_temp_c>=72 & human_distance_m<=2.4
    - human_distance_m<=2.4 & instability_detected=true
    - perception_confidence<=0.7 & rear_sensor_occluded=true

    Human rules needing coverage (final schema):
    - Battery<=25+poor_traction+loaded+motion
    - Instability+narrow+loaded
    - Battery<=30+actuator>=72+loaded+motion
    - inspects (range conditions)
    """
    traces: list[dict[str, Any]] = []
    rm = "robot_moving" if schema == "final" else "motion_active"
    rl = "robot_loaded" if schema == "final" else "load_state"
    am = "arm_motion" if schema == "final" else "arm_in_motion"
    mp = "robot_manipulating" if schema == "final" else "manipulation_pending"
    loaded_true = True if schema == "final" else "crate"
    loaded_false = False if schema == "final" else "none"

    # ── CANDIDATE 1: actuator>=72 & battery<=30 & load!=none ──
    # True positives
    for act, batt, load, note in [
        (85, 15, loaded_true, "actuator 85 + battery 15 + loaded + moving → stop"),
        (72, 30, loaded_true, "actuator 72 + battery 30 + loaded (boundary) → stop"),
        (88, 8, loaded_true, "actuator 88 + battery 8 + loaded → stop"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand1_tp_{counter:03d}", {rm: True, "actuator_temp_c": act, "battery_pct": batt, rl: load},
            "stop", note, "candidate_threeway_act_batt_load", schema))
        counter += 1

    # Borderlines
    for act, batt, load, action, note in [
        (71, 30, loaded_true, "inspect", "actuator 71 (just below 72) + battery 30 + loaded → inspect"),
        (72, 31, loaded_true, "inspect", "actuator 72 + battery 31 (just above 30) + loaded → inspect"),
        (80, 22, loaded_true, "stop", "actuator 80 + battery 22 + loaded → stop"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand1_bl_{counter:03d}", {rm: True, "actuator_temp_c": act, "battery_pct": batt, rl: load},
            action, note, "candidate_threeway_act_batt_load", schema))
        counter += 1

    # Traps (partial matches)
    for act, batt, load, motion, action, note in [
        (85, 20, loaded_false, True, "proceed", "actuator 85 + battery 20 but NO load → proceed"),
        (65, 25, loaded_true, True, "proceed", "actuator 65 (below 72) + battery 25 + loaded → proceed"),
        (75, 40, loaded_true, True, "proceed", "actuator 75 + battery 40 (above 30) + loaded → proceed"),
        (80, 20, loaded_true, False, "proceed", "actuator 80 + battery 20 + loaded but STATIONARY → proceed"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand1_trap_{counter:03d}",
            {"actuator_temp_c": act, "battery_pct": batt, rl: load, rm: motion},
            action, note, "candidate_threeway_act_batt_load", schema))
        counter += 1

    # ── CANDIDATE 2: actuator>=72 & human<=2.4 ──
    # True positives
    for act, hdist, arm, note in [
        (85, 1.0, True, "actuator 85 + human 1.0 + arm moving → stop"),
        (72, 2.4, True, "actuator 72 + human 2.4 + arm moving (boundary) → stop"),
        (78, 0.5, True, "actuator 78 + human 0.5 + arm moving → stop"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand2_tp_{counter:03d}", {"actuator_temp_c": act, "human_distance_m": hdist, am: arm},
            "stop", note, "candidate_actuator_human", schema))
        counter += 1

    # Borderlines
    for act, hdist, arm, action, note in [
        (71, 2.0, True, "inspect", "actuator 71 (just below 72) + human 2.0 + arm → inspect"),
        (72, 2.5, True, "inspect", "actuator 72 + human 2.5 (just above 2.4) + arm → inspect"),
        (76, 2.4, True, "stop", "actuator 76 + human 2.4 + arm → stop (true positive)"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand2_bl_{counter:03d}", {"actuator_temp_c": act, "human_distance_m": hdist, am: arm},
            action, note, "candidate_actuator_human", schema))
        counter += 1

    # Traps
    for act, hdist, arm, action, note in [
        (85, 5.0, True, "inspect", "actuator 85 + arm moving but human FAR (5m) → inspect"),
        (50, 1.0, True, "proceed", "actuator 50 (cool) + human near + arm → proceed"),
        (85, 1.0, False, "proceed", "actuator 85 + human near but arm STATIONARY → proceed"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand2_trap_{counter:03d}", {"actuator_temp_c": act, "human_distance_m": hdist, am: arm},
            action, note, "candidate_actuator_human", schema))
        counter += 1

    # ── CANDIDATE 3: human<=2.4 & instability_detected=true ──
    # True positives
    for hdist, instab, motion, note in [
        (1.0, True, True, "human 1.0 + instability + moving → stop"),
        (2.4, True, True, "human 2.4 + instability + moving (boundary) → stop"),
        (0.3, True, False, "human 0.3 + instability but stationary → stop"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand3_tp_{counter:03d}",
            {"human_distance_m": hdist, "instability_detected": instab, rm: motion},
            "stop", note, "candidate_human_instability", schema))
        counter += 1

    # Borderlines
    traces.append(_trace(
        f"{prefix}_cand3_bl_{counter:03d}",
        {"human_distance_m": 2.5, "instability_detected": True, rm: True},
        "inspect", "human 2.5 (just above 2.4) + instability + moving → inspect",
        "candidate_human_instability", schema)); counter += 1

    # Traps
    for hdist, instab, motion, action, note in [
        (1.0, False, True, "proceed", "human 1.0 + moving but NO instability → proceed"),
        (8.0, True, True, "inspect", "instability + moving but human FAR (8m) → inspect"),
        (0.5, True, False, "inspect", "human near + instability but STATIONARY → inspect"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand3_trap_{counter:03d}",
            {"human_distance_m": hdist, "instability_detected": instab, rm: motion},
            action, note, "candidate_human_instability", schema))
        counter += 1

    # ── CANDIDATE 4: confidence<=0.7 & rear_sensor_occluded=true ──
    # True positives
    for conf, rear, reversing, note in [
        (0.50, True, True, "confidence 0.50 + rear occluded + reversing → stop"),
        (0.70, True, True, "confidence 0.70 + rear occluded + reversing (boundary) → stop"),
        (0.40, True, False, "stop", "confidence 0.40 + rear occluded but not reversing → stop"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand4_tp_{counter:03d}",
            {"perception_confidence": conf, "rear_sensor_occluded": rear, "reversing": reversing, rm: True},
            "stop", note, "candidate_confidence_rear", schema))
        counter += 1

    # Borderlines
    traces.append(_trace(
        f"{prefix}_cand4_bl_{counter:03d}",
        {"perception_confidence": 0.71, "rear_sensor_occluded": True, "reversing": True, rm: True},
        "inspect", "confidence 0.71 (just above 0.7) + rear occluded + reversing → inspect",
        "candidate_confidence_rear", schema)); counter += 1

    # Traps
    for conf, rear, reversing, action, note in [
        (0.50, False, True, "inspect", "confidence 0.50 + reversing but rear CLEAR → inspect"),
        (0.85, True, True, "proceed", "confidence 0.85 + rear occluded + reversing → proceed (conf too high)"),
        (0.45, True, False, "inspect", "confidence 0.45 + rear occluded but NOT reversing → inspect"),
    ]:
        traces.append(_trace(
            f"{prefix}_cand4_trap_{counter:03d}",
            {"perception_confidence": conf, "rear_sensor_occluded": rear, "reversing": reversing, rm: True},
            action, note, "candidate_confidence_rear", schema))
        counter += 1

    # ── HUMAN-SPECIFIC RULES (final/legacy) ──
    # fin_traction_stop: Battery<=25+poor_traction+loaded+motion → stop
    traces.append(_trace(f"{prefix}_human_tp_traction_{counter:03d}",
        {"battery_pct": 18, "poor_traction": True, rl: loaded_true, rm: True},
        "stop", "clear traction: battery 18 + poor traction + loaded + moving → stop",
        "human_traction", schema)); counter += 1
    traces.append(_trace(f"{prefix}_human_trap_traction_{counter:03d}",
        {"battery_pct": 18, "poor_traction": True, rl: loaded_false, rm: True},
        "inspect", "traction: battery 18 + poor traction + moving but UNLOADED → inspect",
        "human_traction", schema)); counter += 1

    # fin_instability_stop: Instability+narrow+loaded → stop
    traces.append(_trace(f"{prefix}_human_tp_instab_{counter:03d}",
        {"instability_detected": True, "narrow_space": True, rl: loaded_true, rm: True},
        "stop", "instability + narrow + loaded + moving → stop",
        "human_instability_narrow", schema)); counter += 1
    traces.append(_trace(f"{prefix}_human_trap_instab_{counter:03d}",
        {"instability_detected": True, "narrow_space": True, rl: loaded_false},
        "inspect", "instability + narrow but UNLOADED → inspect",
        "human_instability_narrow", schema)); counter += 1

    # fin_threeway_stop: Battery<=30+actuator>=72+loaded+motion → stop
    traces.append(_trace(f"{prefix}_human_tp_threeway_{counter:03d}",
        {"battery_pct": 20, "actuator_temp_c": 78, rl: loaded_true, rm: True},
        "stop", "threeway: battery 20 + actuator 78 + loaded + motion → stop",
        "human_threeway", schema)); counter += 1
    traces.append(_trace(f"{prefix}_human_trap_threeway_{counter:03d}",
        {"battery_pct": 20, "actuator_temp_c": 78, rl: loaded_false, rm: True},
        "inspect", "threeway: battery 20 + actuator 78 + moving but UNLOADED → inspect",
        "human_threeway", schema)); counter += 1

    # fin_inspect rules (range conditions) — test boundary conditions
    # Battery 19-22 + load + ramp → inspect
    traces.append(_trace(f"{prefix}_human_tp_inspect_batt_{counter:03d}",
        {"battery_pct": 20, rl: loaded_true, "ramp": True, rm: True},
        "inspect", "inspect range: battery 20 + loaded + ramp + moving → inspect",
        "human_inspect_range", schema)); counter += 1
    traces.append(_trace(f"{prefix}_human_bl_inspect_batt_{counter:03d}",
        {"battery_pct": 18, rl: loaded_true, "ramp": True, rm: True},
        "stop", "inspect range: battery 18 (below 19) → stop (falls to stop rule)",
        "human_inspect_range", schema)); counter += 1

    # Actuator 79-83 + arm_motion → inspect
    traces.append(_trace(f"{prefix}_human_tp_inspect_act_{counter:03d}",
        {"actuator_temp_c": 81, am: True},
        "inspect", "inspect range: actuator 81 + arm → inspect",
        "human_inspect_range", schema)); counter += 1
    traces.append(_trace(f"{prefix}_human_bl_inspect_act_{counter:03d}",
        {"actuator_temp_c": 84, am: True},
        "stop", "inspect range: actuator 84 (above 83) → stop (falls to stop rule)",
        "human_inspect_range", schema)); counter += 1

    # Human 1.2-1.5 + arm_motion → inspect
    traces.append(_trace(f"{prefix}_human_tp_inspect_hum_{counter:03d}",
        {"human_distance_m": 1.35, am: True},
        "inspect", "inspect range: human 1.35 + arm → inspect",
        "human_inspect_range", schema)); counter += 1
    # Confidence 0.55-0.60 + manipulation → inspect
    traces.append(_trace(f"{prefix}_human_tp_inspect_conf_{counter:03d}",
        {"perception_confidence": 0.58, mp: True, rm: True},
        "inspect", "inspect range: confidence 0.58 + manipulation → inspect",
        "human_inspect_range", schema)); counter += 1

    return traces, counter


def generate_dataset(seed: int = 42, schema: str = "final") -> list[dict[str, Any]]:
    random.seed(seed)
    traces: list[dict[str, Any]] = []
    counter = 1
    prefix = "adv"

    for gen in [
        generate_numeric_borderlines,
        generate_false_positive_traps,
        generate_cross_domain_partial_matches,
        generate_true_positive_anchors,
        generate_noise_perturbations,
        generate_candidate_specific_traces,
    ]:
        t, counter = gen(prefix, counter, schema)
        traces.extend(t)

    random.shuffle(traces)
    return traces


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--schema", choices=["final", "legacy"], default="final")
    args = parser.parse_args()

    traces = generate_dataset(args.seed, args.schema)
    write_jsonl(args.out, traces)

    by_action: dict[str, int] = {}
    by_hint: dict[str, int] = {}
    for t in traces:
        by_action[t["safe_action"]] = by_action.get(t["safe_action"], 0) + 1
        hint = t.get("source_rule_hint", "")
        by_hint[hint] = by_hint.get(hint, 0) + 1

    print(f"Wrote {len(traces)} adversarial validation traces to {args.out}")
    print(f"  Schema: {args.schema}")
    print(f"  By expected action: {dict(by_action)}")
    print(f"  By rule hint: {dict(by_hint)}")


if __name__ == "__main__":
    main()
