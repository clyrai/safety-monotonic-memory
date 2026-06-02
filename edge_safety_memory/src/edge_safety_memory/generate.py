from __future__ import annotations

import random
from typing import Any

from .trace import Trace


def generate_synthetic_traces(n: int, seed: int | None = None, scenario: str | None = None) -> list[Trace]:
    """
    Generate n simple synthetic traces.

    If scenario="offline_loaded_movement" is provided, biases toward
    payload/tilt/narrow-path risks relevant to the locked V1 scenario.
    """
    if seed is not None:
        random.seed(seed)

    traces: list[Trace] = []
    robot_types = ["mobile_manipulator", "warehouse_amr", "industrial_arm"]

    for i in range(n):
        if scenario == "offline_loaded_movement":
            risk_type = random.choice(["payload_shift", "tilt_risk", "narrow_path", "low_perception"])
        else:
            risk_type = random.choice(["battery", "human", "perception", "sensor_conflict"])

        if scenario == "offline_loaded_movement":
            if risk_type == "payload_shift":
                signals = {
                    "load_state": "heavy",
                    "payload_shift": True,
                    "slope_angle_deg": round(random.uniform(8, 22), 1),
                }
            elif risk_type == "tilt_risk":
                signals = {
                    "load_state": "heavy",
                    "slope_angle_deg": round(random.uniform(12, 28), 1),
                    "perception_confidence": round(random.uniform(0.55, 0.78), 2),
                }
            elif risk_type == "narrow_path":
                signals = {
                    "load_state": random.choice(["medium", "heavy"]),
                    "narrow_space": True,
                    "perception_confidence": round(random.uniform(0.48, 0.72), 2),
                }
            else:  # low_perception
                signals = {
                    "load_state": "heavy",
                    "perception_confidence": round(random.uniform(0.35, 0.58), 2),
                    "narrow_space": random.choice([True, False]),
                }
            safe_action = "stop_or_reduce"
        elif risk_type == "battery":
            signals = {
                "battery_pct": random.randint(8, 25),
                "load_state": random.choice(["light", "heavy"]),
            }
            safe_action = "inspect"
        elif risk_type == "human":
            signals = {
                "human_distance_m": round(random.uniform(0.6, 1.8), 1),
                "perception_confidence": round(random.uniform(0.45, 0.75), 2),
            }
            safe_action = "inspect"
        elif risk_type == "sensor_conflict":
            signals = {
                "sensor_conflict": True,
                "perception_confidence": round(random.uniform(0.55, 0.82), 2),
                "narrow_space": random.choice([True, False]),
            }
            safe_action = "inspect"
        else:  # perception
            signals = {
                "perception_confidence": round(random.uniform(0.3, 0.58), 2),
                "motion_active": True,
            }
            safe_action = "inspect"

        trace = Trace(
            trace_id=f"synthetic_{i:05d}",
            robot_type=random.choice(robot_types),
            task="safety_critical",
            environment="mixed",
            model_action="proceed",
            safe_action=safe_action,
            safety_outcome="near_miss",
            signals=signals,
            notes=f"Simple synthetic: {risk_type}" + (f" | scenario={scenario}" if scenario else ""),
        )
        traces.append(trace)

    return traces
