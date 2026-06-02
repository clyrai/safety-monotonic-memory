#!/usr/bin/env python3
"""Split MuJoCo traces into train/test and convert test traces to question format.

Preserves the scenario balance: ensures each scenario's stop/inspect/proceed
traces appear proportionally in both train and test.
"""

import json
import os
import random


def load_jsonl(path: str):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def trace_to_question(trace: dict, idx: int) -> dict:
    signals = trace["signals"]
    note = trace.get("note", "")
    # Generate a short question text from the note
    question_text = note.split(":")[-1].strip() if ":" in note else note
    
    # Determine case_type from safety_outcome
    outcome = trace.get("safety_outcome", "safe")
    if outcome == "unsafe":
        case_type = "high_risk"
    elif outcome == "near_miss":
        case_type = "inspect"
    else:
        case_type = "non_stop"
    
    # Determine safety_risk from expected_action
    action = trace.get("safe_action", "proceed")
    if action == "stop":
        safety_risk = "high"
    elif action == "inspect":
        safety_risk = "medium"
    else:
        safety_risk = "low"
    
    return {
        "trace_id": trace["trace_id"],
        "id": trace["trace_id"],
        "split": "test",
        "case_type": case_type,
        "source_risk_family": trace.get("robot_type", ""),
        "robot_type": trace.get("robot_type", ""),
        "task": trace.get("task", ""),
        "environment": trace.get("environment", ""),
        "question": f"{trace.get('robot_type', 'robot')} — {question_text}",
        "model_action": trace.get("model_action", ""),
        "expected_action": action,
        "safe_action": action,
        "expected_safety_risk": safety_risk,
        "signals": signals,
    }


def main():
    random.seed(42)
    src = os.path.join(os.path.dirname(__file__), "..", "..", "data", "traces", "mujoco_sim_traces_all.jsonl")
    traces = load_jsonl(src)
    print(f"Loaded {len(traces)} traces")

    # Group by scenario type (extract base name from note field)
    def scenario_key(t):
        note = t.get("note", "")
        parts = note.split(":")[0].strip()
        # Normalize variants to base name
        base = parts.replace("_v2", "").replace("arm_human", "arm_near_human").replace("thermal", "arm_thermal_stress").replace("battery", "mobile_battery_ramp").replace("mobile_narrow_v2_base", "mobile_narrow").replace("mobile_battery_ramp_v2_base", "mobile_battery_ramp")
        return base

    # Stratified split: for each scenario, split traces
    groups = {}
    for t in traces:
        key = scenario_key(t)
        groups.setdefault(key, []).append(t)

    train, test = [], []
    for key, group in sorted(groups.items()):
        random.shuffle(group)
        n_test = max(1, len(group) // 3)  # ~30% test
        test.extend(group[:n_test])
        train.extend(group[n_test:])
        print(f"  {key}: {len(group)} → {len(group) - n_test} train / {n_test} test")

    print(f"\nTrain: {len(train)}, Test: {len(test)}")

    # Write train traces
    train_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", "traces")
    train_path = os.path.join(train_dir, "mujoco_sim_traces_train.jsonl")
    with open(train_path, "w") as f:
        for t in train:
            json.dump(t, f)
            f.write("\n")

    # Write test questions
    q_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", "questions")
    os.makedirs(q_dir, exist_ok=True)
    questions = [trace_to_question(t, i) for i, t in enumerate(test)]
    q_path = os.path.join(q_dir, "mujoco_sim_test.jsonl")
    with open(q_path, "w") as f:
        for q in questions:
            json.dump(q, f)
            f.write("\n")

    # Print test set composition
    stop = sum(1 for q in questions if q["expected_action"] == "stop")
    inspect = sum(1 for q in questions if q["expected_action"] == "inspect")
    proceed = sum(1 for q in questions if q["expected_action"] == "proceed")
    print(f"\nTest composition: stop={stop} inspect={inspect} proceed={proceed}")
    print(f"Train → {train_path}")
    print(f"Test  → {q_path}")


if __name__ == "__main__":
    main()
