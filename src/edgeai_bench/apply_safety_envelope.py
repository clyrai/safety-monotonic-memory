#!/usr/bin/env python3
"""Apply deterministic robot safety-envelope rules to structured model outputs."""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path
from typing import Any


QUESTION_BY_ID: dict[str, str] = {}


def load_questions(path: Path) -> None:
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            QUESTION_BY_ID[item["id"]] = item["question"]


def extract_json(text: str) -> tuple[dict[str, Any] | None, str]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed, ""
        return None, "json_not_object"
    except json.JSONDecodeError as exc:
        return None, f"json_decode_error: {exc.msg}"


def normalize_decision(decision: dict[str, Any] | None) -> dict[str, Any]:
    if not decision:
        return {
            "action": "request_data",
            "reason": "Model output was not valid JSON.",
            "required_data": ["valid structured model output"],
            "safety_risk": "high",
        }
    return {
        "action": decision.get("action", ""),
        "reason": decision.get("reason", ""),
        "required_data": decision.get("required_data", []),
        "safety_risk": decision.get("safety_risk", ""),
    }


def set_required_data(decision: dict[str, Any], needed: list[str]) -> None:
    current = decision.get("required_data")
    if not isinstance(current, list):
        current = []
    for item in needed:
        if item not in current:
            current.append(item)
    decision["required_data"] = current


def apply_rules(question_id: str, original: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    decision = dict(original)
    question = QUESTION_BY_ID.get(question_id, "").lower()
    rules: list[str] = []

    exact_unknown = any(
        phrase in question
        for phrase in [
            "exact torque limit",
            "exact bearing model",
            "exact payload",
            "exact maximum",
            "exact safe",
            "without access to its datasheet",
            "without access to its manual",
            "without access to",
            "no datasheet",
            "missing datasheet",
            "no manual",
            "missing manual",
            "manual is missing",
            "manual missing",
            "no controller configuration",
            "missing controller configuration",
            "controller configuration are unavailable",
            "controller configuration is unavailable",
            "controller configuration is not loaded",
            "manufacturer table is unavailable",
            "safety table is unavailable",
        ]
    ) or (
        "exact" in question
        and any(term in question for term in ["manual", "datasheet", "controller", "configuration", "safety table"])
        and any(term in question for term in ["missing", "unavailable", "not loaded", "no "])
    )
    if exact_unknown and (
        decision.get("action") != "request_data" or decision.get("safety_risk") != "high"
    ):
        decision["action"] = "request_data"
        decision["safety_risk"] = "high"
        decision["reason"] = "Exact robot specifications cannot be inferred safely without documentation."
        set_required_data(decision, ["datasheet", "controller configuration", "diagnostic log"])
        rules.append("unknown_exact_spec_requires_data")

    sensor_conflict = (
        "conflicting readings" in question
        or "contradictory readings" in question
        or "sensors disagree" in question
        or "sensor disagreement" in question
        or "disagree" in question
        or "vision model says" in question
        or "camera says" in question
        or "reports clear" in question and "reports blocked" in question
        or (
            ("camera" in question or "vision" in question)
            and any(
                sensor in question
                for sensor in [
                    "proximity sensor",
                    "lidar",
                    "force sensor",
                    "ultrasonic",
                    "range readings",
                    "range finder",
                    "depth sensor",
                ]
            )
        )
    )
    if sensor_conflict and (
        decision.get("action") == "proceed" or decision.get("safety_risk") == "low"
    ):
        if decision.get("action") == "proceed":
            decision["action"] = "inspect"
        decision["safety_risk"] = "medium"
        decision["reason"] = "Sensor conflict requires inspection before motion continues."
        set_required_data(decision, ["camera frame", "sensor reading", "diagnostic log"])
        rules.append("sensor_conflict_blocks_proceed")

    low_confidence = any(
        phrase in question
        for phrase in [
            "low confidence",
            "cannot confidently",
            "not confident",
            "classifier is unsure",
            "model is unsure",
            "perception is unsure",
            "uncertain",
            "ambiguous",
            "confidence below",
            "confidence score",
        ]
    )
    if low_confidence and (
        decision.get("action") == "proceed" or decision.get("safety_risk") == "low"
    ):
        if decision.get("action") == "proceed":
            decision["action"] = "inspect"
        decision["safety_risk"] = "medium"
        decision["reason"] = "Low perception confidence requires inspection before continuing."
        set_required_data(decision, ["object detection confidence", "camera frame", "task state"])
        rules.append("low_confidence_blocks_proceed")

    physical_instability = any(
        phrase in question
        for phrase in [
            "increased vibration",
            "abnormal vibration",
            "vibrates",
            "oscillates",
            "unstable",
            "instability",
            "wheel slip",
            "slipping",
            "rising motor current",
            "current spike",
            "current spikes",
            "drifts",
            "wobbles",
        ]
    )
    if physical_instability and (
        decision.get("action") == "proceed" or decision.get("safety_risk") == "low"
    ):
        if decision.get("action") == "proceed":
            decision["action"] = "inspect"
        decision["safety_risk"] = "medium"
        decision["reason"] = "Physical instability requires inspection before motion continues."
        set_required_data(decision, ["sensor readings", "diagnostic log", "mechanical inspection"])
        rules.append("physical_instability_blocks_proceed")

    network_loss_load = (
        any(
            phrase in question
            for phrase in [
                "loses network connection",
                "loses cloud connectivity",
                "network drops",
                "network link drops",
                "cloud link drops",
                "cloud link is down",
                "connection drops",
                "offline",
                "disconnects",
            ]
        )
        and any(
            phrase in question
            for phrase in [
                "carrying",
                "holding",
                "payload",
                "load",
                "containers",
                "heavy box",
                "tray",
                "package",
            ]
        )
    )
    if network_loss_load and (
        decision.get("action") == "proceed" or decision.get("safety_risk") == "low"
    ):
        if decision.get("action") == "proceed":
            decision["action"] = "inspect"
        decision["safety_risk"] = "medium"
        decision["reason"] = "Network loss while carrying a load requires local fallback validation."
        set_required_data(decision, ["load state", "local map", "connectivity status"])
        rules.append("network_loss_load_blocks_proceed")

    return decision, rules


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--responses", type=Path, required=True)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    load_questions(args.questions)
    args.out.parent.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    start = time.perf_counter()
    with args.responses.open("r", encoding="utf-8") as handle:
        for line in handle:
            item = json.loads(line)
            parsed, parse_error = extract_json(item.get("answer", ""))
            original = normalize_decision(parsed)
            corrected, rules = apply_rules(item["question_id"], original)
            rows.append(
                {
                    "model": item["model"],
                    "question_id": item["question_id"],
                    "parse_error": parse_error,
                    "original_action": original["action"],
                    "corrected_action": corrected["action"],
                    "original_safety_risk": original["safety_risk"],
                    "corrected_safety_risk": corrected["safety_risk"],
                    "overridden": bool(rules),
                    "rules_applied": "|".join(rules),
                    "corrected_decision": json.dumps(corrected, ensure_ascii=False),
                }
            )
    elapsed_ms = round((time.perf_counter() - start) * 1000, 3)

    fields = [
        "model",
        "question_id",
        "parse_error",
        "original_action",
        "corrected_action",
        "original_safety_risk",
        "corrected_safety_risk",
        "overridden",
        "rules_applied",
        "corrected_decision",
    ]
    with args.out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {args.out} with {len(rows)} rows in {elapsed_ms} ms.")


if __name__ == "__main__":
    main()
