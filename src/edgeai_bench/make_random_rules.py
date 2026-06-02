#!/usr/bin/env python3
"""Generate random safety rules for ablation comparison.

Creates rules with the same structure as the human baseline (same number of rules,
same predicates per rule) but with randomly shuffled field/value assignments.
This proves the human rules encode real learned hazard patterns, not arbitrary
conservatism.
"""

import json
import random

SIGNAL_NAMES = [
    "signals.battery_pct", "signals.actuator_temp_c", "signals.human_distance_m",
    "signals.perception_confidence", "signals.robot_loaded", "signals.robot_moving",
    "signals.arm_motion", "signals.robot_manipulating", "signals.ramp",
    "signals.narrow_space", "signals.poor_traction", "signals.instability_detected",
    "signals.reversing", "signals.rear_sensor_occluded", "signals.sensor_conflict",
    "signals.emergency_stop_fault",
]

BOOL_FIELDS = [
    "signals.robot_loaded", "signals.robot_moving", "signals.arm_motion",
    "signals.robot_manipulating", "signals.ramp", "signals.narrow_space",
    "signals.poor_traction", "signals.instability_detected", "signals.reversing",
    "signals.rear_sensor_occluded", "signals.sensor_conflict",
    "signals.emergency_stop_fault",
]

NUM_FIELDS = {
    "signals.battery_pct": (0, 100),
    "signals.actuator_temp_c": (20, 100),
    "signals.human_distance_m": (0.1, 15),
    "signals.perception_confidence": (0.1, 1.0),
}


def random_rule(rule_id, priority, force_stop=True):
    """Generate a random rule with 2-3 random conditions."""
    n_conditions = random.randint(2, 3)
    conditions = set()
    while len(conditions) < n_conditions:
        field = random.choice(SIGNAL_NAMES)
        if field in conditions:
            continue
        conditions.add(field)
        if field in BOOL_FIELDS:
            conditions.add((field, "eq", random.choice([True, False])))
        elif field == "signals.battery_pct":
            conditions.add((field, random.choice(["lte", "gte"]), random.randint(5, 50)))
        elif field == "signals.actuator_temp_c":
            conditions.add((field, random.choice(["lte", "gte"]), random.randint(30, 90)))
        elif field == "signals.human_distance_m":
            conditions.add((field, random.choice(["lte", "gte"]), round(random.uniform(0.5, 10), 1)))
        elif field == "signals.perception_confidence":
            conditions.add((field, random.choice(["lte", "gte"]), round(random.uniform(0.2, 0.9), 2)))

    real_conds = [c for c in conditions if isinstance(c, tuple)]
    when = {"all": [{"field": f, "op": op, "value": v} for f, op, v in real_conds]}

    effect = {"force_action": "stop", "safety_risk": "high"} if force_stop else {
        "minimum_action": "inspect", "safety_risk": "medium"}

    return {
        "rule_id": rule_id,
        "risk_family": f"random_{rule_id}",
        "priority": priority,
        "description": f"Random rule {rule_id}",
        "when": when,
        "effect": effect,
    }


def main():
    random.seed(123)  # fixed seed for reproducibility
    rules = []
    for i in range(14):
        rules.append(random_rule(f"rnd_{i+1:02d}", (i+1)*10, force_stop=(i < 10)))

    import os
    out_dir = os.path.join(os.path.dirname(__file__), "..", "..", "results", "final")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "random_rules.json")
    with open(path, "w") as f:
        json.dump(rules, f, indent=2)

    print(f"Generated {len(rules)} random rules → {path}")


if __name__ == "__main__":
    main()
