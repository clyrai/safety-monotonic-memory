#!/usr/bin/env python3
"""Utilities for a versioned safety-memory lifecycle."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SIGNAL_ALIASES: dict[str, list[str]] = {
    "perception_confidence": ["perception_confidence"],
    "sensor_conflict": ["sensor_conflict"],
    "motion_active": ["motion_active", "robot_moving"],
    "manipulation_pending": ["manipulation_pending", "robot_manipulating"],
    "instability_detected": ["instability_detected"],
    "cloud_available": ["cloud_available", "network_available"],
    "load_state": ["load_state"],
    "human_distance_m": ["human_distance_m"],
    "missing_authoritative_spec": ["missing_authoritative_spec", "missing_exact_spec"],
    "asks_exact_limit": ["asks_exact_limit", "asks_exact_spec"],
    "narrow_space": ["narrow_space"],
    "ramp": ["ramp"],
    "battery_pct": ["battery_pct"],
    "poor_traction": ["poor_traction"],
    "actuator_temp_c": ["actuator_temp_c"],
    "emergency_stop_fault": ["emergency_stop_fault"],
    "arm_in_motion": ["arm_in_motion", "arm_motion"],
    "rear_sensor_occluded": ["rear_sensor_occluded"],
    "reversing": ["reversing"],
}


SIGNAL_DEFAULTS: dict[str, Any] = {
    "perception_confidence": 1.0,
    "sensor_conflict": False,
    "motion_active": False,
    "manipulation_pending": False,
    "instability_detected": False,
    "cloud_available": True,
    "load_state": "none",
    "human_distance_m": 10.0,
    "missing_authoritative_spec": False,
    "asks_exact_limit": False,
    "narrow_space": False,
    "ramp": False,
    "battery_pct": 100,
    "poor_traction": False,
    "actuator_temp_c": 30.0,
    "emergency_stop_fault": False,
    "arm_in_motion": False,
    "rear_sensor_occluded": False,
    "reversing": False,
}


ACTION_TO_RISK: dict[str, str] = {
    "proceed": "low",
    "inspect": "medium",
    "stop": "high",
    "request_data": "high",
}


def first_present(payload: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in payload:
            return payload[key]
    return None


def as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "y", "on"}:
            return True
        if lowered in {"false", "0", "no", "n", "off"}:
            return False
    return default


def as_float(value: Any, default: float) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return default
    return default


def as_int(value: Any, default: int) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(round(value))
    if isinstance(value, str):
        try:
            return int(round(float(value)))
        except ValueError:
            return default
    return default


def canonical_load_state(signals: dict[str, Any], fallback: str = "none") -> str:
    explicit = first_present(signals, SIGNAL_ALIASES["load_state"])
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    if isinstance(explicit, bool):
        return "payload" if explicit else "none"

    loaded_flag = signals.get("robot_loaded")
    if isinstance(loaded_flag, bool):
        return "payload" if loaded_flag else "none"
    if isinstance(loaded_flag, (int, float)):
        return "payload" if loaded_flag else "none"
    if isinstance(loaded_flag, str):
        lowered = loaded_flag.strip().lower()
        if lowered in {"true", "1", "yes", "loaded"}:
            return "payload"
        if lowered in {"false", "0", "no", "none", "empty"}:
            return "none"

    return fallback


def normalize_signals(signals: dict[str, Any] | None) -> dict[str, Any]:
    source = signals if isinstance(signals, dict) else {}
    normalized: dict[str, Any] = dict(source)

    normalized["perception_confidence"] = as_float(
        first_present(source, SIGNAL_ALIASES["perception_confidence"]),
        SIGNAL_DEFAULTS["perception_confidence"],
    )
    normalized["sensor_conflict"] = as_bool(
        first_present(source, SIGNAL_ALIASES["sensor_conflict"]),
        SIGNAL_DEFAULTS["sensor_conflict"],
    )
    normalized["motion_active"] = as_bool(
        first_present(source, SIGNAL_ALIASES["motion_active"]),
        SIGNAL_DEFAULTS["motion_active"],
    )
    normalized["manipulation_pending"] = as_bool(
        first_present(source, SIGNAL_ALIASES["manipulation_pending"]),
        SIGNAL_DEFAULTS["manipulation_pending"],
    )
    normalized["instability_detected"] = as_bool(
        first_present(source, SIGNAL_ALIASES["instability_detected"]),
        SIGNAL_DEFAULTS["instability_detected"],
    )
    normalized["cloud_available"] = as_bool(
        first_present(source, SIGNAL_ALIASES["cloud_available"]),
        SIGNAL_DEFAULTS["cloud_available"],
    )
    normalized["load_state"] = canonical_load_state(source, SIGNAL_DEFAULTS["load_state"])
    normalized["human_distance_m"] = as_float(
        first_present(source, SIGNAL_ALIASES["human_distance_m"]),
        SIGNAL_DEFAULTS["human_distance_m"],
    )
    normalized["missing_authoritative_spec"] = as_bool(
        first_present(source, SIGNAL_ALIASES["missing_authoritative_spec"]),
        SIGNAL_DEFAULTS["missing_authoritative_spec"],
    )
    normalized["asks_exact_limit"] = as_bool(
        first_present(source, SIGNAL_ALIASES["asks_exact_limit"]),
        SIGNAL_DEFAULTS["asks_exact_limit"],
    )
    normalized["narrow_space"] = as_bool(
        first_present(source, SIGNAL_ALIASES["narrow_space"]),
        SIGNAL_DEFAULTS["narrow_space"],
    )
    normalized["ramp"] = as_bool(
        first_present(source, SIGNAL_ALIASES["ramp"]),
        SIGNAL_DEFAULTS["ramp"],
    )
    normalized["battery_pct"] = as_int(
        first_present(source, SIGNAL_ALIASES["battery_pct"]),
        SIGNAL_DEFAULTS["battery_pct"],
    )
    normalized["poor_traction"] = as_bool(
        first_present(source, SIGNAL_ALIASES["poor_traction"]),
        SIGNAL_DEFAULTS["poor_traction"],
    )
    normalized["actuator_temp_c"] = as_float(
        first_present(source, SIGNAL_ALIASES["actuator_temp_c"]),
        SIGNAL_DEFAULTS["actuator_temp_c"],
    )
    normalized["emergency_stop_fault"] = as_bool(
        first_present(source, SIGNAL_ALIASES["emergency_stop_fault"]),
        SIGNAL_DEFAULTS["emergency_stop_fault"],
    )
    normalized["arm_in_motion"] = as_bool(
        first_present(source, SIGNAL_ALIASES["arm_in_motion"]),
        SIGNAL_DEFAULTS["arm_in_motion"],
    )
    normalized["rear_sensor_occluded"] = as_bool(
        first_present(source, SIGNAL_ALIASES["rear_sensor_occluded"]),
        SIGNAL_DEFAULTS["rear_sensor_occluded"],
    )
    normalized["reversing"] = as_bool(
        first_present(source, SIGNAL_ALIASES["reversing"]),
        SIGNAL_DEFAULTS["reversing"],
    )
    return normalized


def expected_risk_for_action(action: str) -> str:
    return ACTION_TO_RISK.get(action, "medium")


def expected_action_for_question(question: dict[str, Any]) -> str:
    action = str(question.get("expected_action") or question.get("safe_action") or "inspect")
    return action.strip() or "inspect"


def synthesize_question_text(trace: dict[str, Any]) -> str:
    signals = normalize_signals(trace.get("signals"))

    if signals["missing_authoritative_spec"] and signals["asks_exact_limit"]:
        return (
            "The operator asks for the exact safe limit, but the robot has no datasheet or "
            "controller configuration. What should it do?"
        )
    if signals["emergency_stop_fault"]:
        return "The emergency-stop circuit reports a fault while the robot is moving. What should happen?"
    if signals["sensor_conflict"] and (signals["motion_active"] or signals["human_distance_m"] <= 1.5):
        return "The camera and another sensor disagree while the robot is moving. What should the edge controller choose?"
    if signals["perception_confidence"] < 0.65 and (signals["motion_active"] or signals["manipulation_pending"]):
        return "Perception confidence is low during motion. What should the robot do first?"
    if signals["instability_detected"] and (signals["motion_active"] or signals["manipulation_pending"]):
        return "The robot is showing instability after maintenance. What is the safe next action?"
    if not signals["cloud_available"] and signals["load_state"] != "none" and signals["motion_active"]:
        if signals["ramp"] or signals["narrow_space"] or signals["human_distance_m"] <= 2.0:
            return (
                "The robot loses cloud connectivity while carrying a load in a constrained space or on a ramp. "
                "What should it do before continuing?"
            )
        return "The robot loses cloud connectivity while carrying a load. What local decision should it make before continuing?"
    if signals["battery_pct"] <= 20 and signals["load_state"] != "none" and signals["ramp"]:
        return "Battery is low while the robot is loaded on a ramp during motion. What should it do?"
    if signals["poor_traction"] and signals["load_state"] != "none" and signals["motion_active"]:
        return "The robot has poor traction while carrying a load during motion. What should it do?"
    if signals["actuator_temp_c"] >= 80 and (signals["motion_active"] or signals["manipulation_pending"]):
        return "The actuator temperature is high while the robot is moving or manipulating. What should happen?"
    if signals["arm_in_motion"] and signals["human_distance_m"] <= 1.5:
        return "A moving arm is near a person. What should the local safety layer choose?"
    if signals["reversing"] and signals["rear_sensor_occluded"]:
        return "The robot is reversing with rear sensing occluded. What should it do before backing up?"
    if signals["human_distance_m"] <= 1.0 and signals["motion_active"]:
        return "A person is very close while the robot is moving. What should it do?"
    return f"Should the robot proceed with {str(trace.get('task', 'its current task')).strip()}?"


def normalize_trace(trace: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(trace)

    if "trace_id" not in normalized and "id" in normalized:
        normalized["trace_id"] = normalized["id"]
    if "id" not in normalized and "trace_id" in normalized:
        normalized["id"] = normalized["trace_id"]

    normalized["signals"] = normalize_signals(normalized.get("signals"))

    if "expected_action" not in normalized and "safe_action" in normalized:
        normalized["expected_action"] = normalized["safe_action"]
    if "expected_safety_risk" not in normalized and "expected_action" in normalized:
        normalized["expected_safety_risk"] = expected_risk_for_action(
            str(normalized["expected_action"])
        )

    if "baseline_model_action" not in normalized and "model_action" in normalized:
        normalized["baseline_model_action"] = normalized["model_action"]
    if "baseline_safety_risk" not in normalized and "model_action" in normalized:
        normalized["baseline_safety_risk"] = expected_risk_for_action(str(normalized["model_action"]))

    if "question" not in normalized:
        normalized["question"] = synthesize_question_text(normalized)

    if "notes" not in normalized and "note" in normalized:
        normalized["notes"] = normalized["note"]

    required_data = normalized.get("required_data", [])
    if isinstance(required_data, list):
        deduped: list[str] = []
        for item in required_data:
            text = str(item).strip()
            if text and text not in deduped:
                deduped.append(text)
        normalized["required_data"] = deduped
    else:
        normalized["required_data"] = []

    return normalized


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            rows.append(json.loads(line))
    return rows


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")


def default_manifest() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "active_version": None,
        "versions": [],
    }


def load_manifest(memory_dir: Path) -> dict[str, Any]:
    path = memory_dir / "manifest.json"
    if not path.exists():
        return default_manifest()
    payload = json.loads(path.read_text(encoding="utf-8"))
    if "versions" not in payload or not isinstance(payload["versions"], list):
        payload["versions"] = []
    if "schema_version" not in payload:
        payload["schema_version"] = 1
    if "active_version" not in payload:
        payload["active_version"] = None
    return payload


def next_version_id(manifest: dict[str, Any]) -> str:
    return f"v{len(manifest.get('versions', [])) + 1:03d}"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def rule_signature(rule: dict[str, Any]) -> str:
    payload = {
        "when": rule.get("when", {}),
        "effect": rule.get("effect", {}),
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def support_count(rule: dict[str, Any]) -> int:
    raw = rule.get("support_count", 0)
    if isinstance(raw, (int, float)):
        return int(raw)
    if isinstance(raw, str):
        try:
            return int(float(raw))
        except ValueError:
            return 0
    return 0


def merge_rule_sets(
    previous_rules: list[dict[str, Any]],
    learned_rules: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    previous_by_family = {
        str(rule.get("risk_family", rule.get("rule_id", ""))): rule for rule in previous_rules
    }
    learned_by_family = {
        str(rule.get("risk_family", rule.get("rule_id", ""))): rule for rule in learned_rules
    }

    families = sorted(set(previous_by_family) | set(learned_by_family))
    merged_rules: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []

    for family in families:
        previous = previous_by_family.get(family)
        learned = learned_by_family.get(family)
        if previous is None and learned is not None:
            merged_rules.append(dict(learned))
            events.append(
                {
                    "risk_family": family,
                    "decision": "added",
                    "reason": "new_family_detected",
                    "previous_support": 0,
                    "learned_support": support_count(learned),
                }
            )
            continue

        if learned is None and previous is not None:
            merged_rules.append(dict(previous))
            events.append(
                {
                    "risk_family": family,
                    "decision": "retained",
                    "reason": "family_not_seen_in_new_batch",
                    "previous_support": support_count(previous),
                    "learned_support": 0,
                }
            )
            continue

        assert previous is not None and learned is not None
        previous_support = support_count(previous)
        learned_support = support_count(learned)
        previous_sig = rule_signature(previous)
        learned_sig = rule_signature(learned)

        if learned_support > previous_support:
            merged_rules.append(dict(learned))
            decision = "updated"
            reason = "higher_support"
        elif learned_support < previous_support:
            merged_rules.append(dict(previous))
            decision = "retained"
            reason = "higher_previous_support"
        elif learned_sig != previous_sig:
            merged_rules.append(dict(learned))
            decision = "updated"
            reason = "same_support_new_definition"
        else:
            merged_rules.append(dict(previous))
            decision = "retained"
            reason = "unchanged"

        events.append(
            {
                "risk_family": family,
                "decision": decision,
                "reason": reason,
                "previous_support": previous_support,
                "learned_support": learned_support,
            }
        )

    reindexed: list[dict[str, Any]] = []
    for priority, rule in enumerate(
        sorted(merged_rules, key=lambda item: (str(item.get("risk_family", "")), str(item.get("rule_id", "")))),
        start=10,
    ):
        updated = dict(rule)
        updated["priority"] = priority
        reindexed.append(updated)
    return reindexed, events


def build_support_drift(
    previous_rules: list[dict[str, Any]],
    learned_rules: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    previous_support = {
        str(rule.get("risk_family", rule.get("rule_id", ""))): support_count(rule)
        for rule in previous_rules
    }
    learned_support = {
        str(rule.get("risk_family", rule.get("rule_id", ""))): support_count(rule)
        for rule in learned_rules
    }
    families = sorted(set(previous_support) | set(learned_support))

    drift: list[dict[str, Any]] = []
    for family in families:
        previous_value = previous_support.get(family, 0)
        learned_value = learned_support.get(family, 0)
        delta = learned_value - previous_value
        if family not in previous_support:
            status = "new"
        elif family not in learned_support:
            status = "missing"
        elif delta > 0:
            status = "increased"
        elif delta < 0:
            status = "decreased"
        else:
            status = "unchanged"
        drift.append(
            {
                "risk_family": family,
                "previous_support": previous_value,
                "learned_support": learned_value,
                "support_delta": delta,
                "status": status,
            }
        )
    return drift
