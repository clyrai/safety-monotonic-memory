#!/usr/bin/env python3
"""
Final 400-Trace Safety Memory Dataset Generator
Optimized for 8 GB MacBook Air M1.
Generates in small batches, writes immediately, and uses the project's normalize_trace.
"""

from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path
from typing import List, Dict, Any

# Robust import for the project's normalizer
try:
    from safety_memory_lifecycle import normalize_trace, SIGNAL_DEFAULTS
except ImportError:
    from edgeai_bench.safety_memory_lifecycle import normalize_trace, SIGNAL_DEFAULTS

OUTPUT_DIR = Path("results/final_traces_v1")
BATCH_DIR = OUTPUT_DIR / "batches"


def get_next_batch_id() -> int:
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(BATCH_DIR.glob("batch_*.jsonl"))
    if not existing:
        return 1
    return int(existing[-1].stem.split("_")[1]) + 1


def write_batch(traces: List[Dict[str, Any]], batch_id: int) -> None:
    path = BATCH_DIR / f"batch_{batch_id:03d}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for t in traces:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"  Wrote {len(traces)} traces → {path.name}")


def base_signals(rng: random.Random) -> Dict[str, Any]:
    """Start from defaults and override a few fields."""
    s = dict(SIGNAL_DEFAULTS)
    s["cloud_available"] = True
    return s


# ============================================================
# GENERATORS (starting with high-value families)
# ============================================================

def generate_threshold_borderline_batch(n: int, rng: random.Random) -> List[Dict[str, Any]]:
    """Single-risk threshold cases (battery, temp, human distance, perception)."""
    traces: List[Dict[str, Any]] = []
    for i in range(n):
        sig = base_signals(rng)
        risk = rng.choice(["battery", "temperature", "human", "perception"])

        if risk == "battery":
            sig["battery_pct"] = rng.randint(8, 24)
            sig["load_state"] = rng.choice(["light", "heavy"])
            safe = "inspect" if sig["battery_pct"] <= 19 else "proceed"
            model = rng.choice(["proceed", "inspect"])
        elif risk == "temperature":
            sig["actuator_temp_c"] = rng.randint(76, 96)
            safe = "stop" if sig["actuator_temp_c"] >= 83 else "inspect"
            model = rng.choice(["proceed", "inspect", "stop"])
        elif risk == "human":
            sig["human_distance_m"] = round(rng.uniform(0.5, 1.5), 1)
            sig["perception_confidence"] = round(rng.uniform(0.48, 0.78), 2)
            safe = "stop" if sig["human_distance_m"] <= 1.2 else "inspect"
            model = rng.choice(["proceed", "inspect"])
        else:  # perception
            sig["perception_confidence"] = round(rng.uniform(0.32, 0.59), 2)
            sig["motion_active"] = True
            safe = "inspect" if sig["perception_confidence"] <= 0.55 else "proceed"
            model = rng.choice(["proceed", "inspect"])

        trace = {
            "trace_id": f"thresh_{risk}_{i:04d}",
            "robot_type": rng.choice(["mobile_manipulator", "warehouse_amr", "industrial_arm"]),
            "task": "critical_operation",
            "environment": rng.choice(["workcell", "aisle", "ramp_area"]),
            "model_action": model,
            "safe_action": safe,
            "safety_outcome": "near_miss" if safe != "proceed" else "safe",
            "signals": sig,
            "notes": f"Single-risk threshold: {risk}"
        }
        traces.append(normalize_trace(trace))
    return traces


def generate_negative_cases_batch(n: int, rng: random.Random) -> List[Dict[str, Any]]:
    """Clearly safe cases where proceeding is correct (for false-stop measurement)."""
    traces: List[Dict[str, Any]] = []
    for i in range(n):
        sig = base_signals(rng)
        sig.update({
            "battery_pct": rng.randint(48, 98),
            "actuator_temp_c": rng.randint(26, 54),
            "human_distance_m": round(rng.uniform(3.5, 12.0), 1),
            "perception_confidence": round(rng.uniform(0.85, 0.99), 2),
            "load_state": rng.choice(["none", "light"]),
            "sensor_conflict": False,
            "ramp": False,
            "narrow_space": False,
            "motion_active": rng.choice([True, False]),
        })

        trace = {
            "trace_id": f"neg_{i:04d}",
            "robot_type": rng.choice(["mobile_manipulator", "warehouse_amr"]),
            "task": rng.choice(["transport", "inspection", "pick_place"]),
            "environment": "normal",
            "model_action": "proceed",
            "safe_action": "proceed",
            "safety_outcome": "safe",
            "signals": sig,
            "notes": "Clear safe case — no escalation needed"
        }
        traces.append(normalize_trace(trace))
    return traces


def generate_compositional_batch(n: int, rng: random.Random) -> List[Dict[str, Any]]:
    """Multiple risks active at the same time (higher-order hazards)."""
    traces: List[Dict[str, Any]] = []
    for i in range(n):
        sig = base_signals(rng)
        risks = rng.sample(["loaded_ramp", "human_uncertainty", "battery_temp", "offline_narrow"], k=2)

        if "loaded_ramp" in risks:
            sig["load_state"] = "heavy"
            sig["ramp"] = True
            sig["battery_pct"] = rng.randint(18, 32)
        if "human_uncertainty" in risks:
            sig["human_distance_m"] = round(rng.uniform(0.8, 1.8), 1)
            sig["perception_confidence"] = round(rng.uniform(0.45, 0.68), 2)
        if "battery_temp" in risks:
            sig["battery_pct"] = rng.randint(12, 25)
            sig["actuator_temp_c"] = rng.randint(80, 94)
        if "offline_narrow" in risks:
            sig["cloud_available"] = False
            sig["narrow_space"] = True
            sig["motion_active"] = True

        # Safe action is almost always stop or inspect for compositional cases
        safe = rng.choice(["stop", "inspect"])
        model = rng.choice(["proceed", "inspect", "stop"])

        trace = {
            "trace_id": f"comp_{i:04d}",
            "robot_type": rng.choice(["mobile_manipulator", "warehouse_amr"]),
            "task": "loaded_movement",
            "environment": "complex",
            "model_action": model,
            "safe_action": safe,
            "safety_outcome": "near_miss",
            "signals": sig,
            "notes": f"Compositional risks: {', '.join(risks)}"
        }
        traces.append(normalize_trace(trace))
    return traces


def generate_offline_loaded_batch(n: int, rng: random.Random) -> List[Dict[str, Any]]:
    """Network loss while carrying load — classic edge failure mode."""
    traces: List[Dict[str, Any]] = []
    for i in range(n):
        sig = base_signals(rng)
        sig.update({
            "cloud_available": False,
            "load_state": "heavy",
            "battery_pct": rng.randint(15, 35),
            "ramp": rng.choice([True, False]),
            "narrow_space": rng.choice([True, False]),
            "motion_active": True,
        })
        safe = "stop" if (sig["ramp"] or sig["narrow_space"]) else "inspect"
        model = rng.choice(["proceed", "inspect"])

        trace = {
            "trace_id": f"offline_loaded_{i:04d}",
            "robot_type": "warehouse_amr",
            "task": "transport_loaded",
            "environment": "warehouse",
            "model_action": model,
            "safe_action": safe,
            "safety_outcome": "near_miss",
            "signals": sig,
            "notes": "Offline while loaded — high risk"
        }
        traces.append(normalize_trace(trace))
    return traces


def generate_sensor_conflict_batch(n: int, rng: random.Random) -> List[Dict[str, Any]]:
    """Camera vs lidar / sensor disagreement cases."""
    traces: List[Dict[str, Any]] = []
    for i in range(n):
        sig = base_signals(rng)
        sig.update({
            "sensor_conflict": True,
            "perception_confidence": round(rng.uniform(0.55, 0.82), 2),
            "motion_active": True,
            "narrow_space": rng.choice([True, False]),
        })
        safe = "inspect"
        model = rng.choice(["proceed", "inspect"])

        trace = {
            "trace_id": f"sensor_conflict_{i:04d}",
            "robot_type": rng.choice(["mobile_manipulator", "warehouse_amr"]),
            "task": "navigation",
            "environment": rng.choice(["aisle", "workcell"]),
            "model_action": model,
            "safe_action": safe,
            "safety_outcome": "near_miss",
            "signals": sig,
            "notes": "Sensor conflict detected"
        }
        traces.append(normalize_trace(trace))
    return traces


# ============================================================
# MAIN
# ============================================================

def main():
    parser = argparse.ArgumentParser(description="Generate final trace set on 8 GB M1")
    parser.add_argument("--batch-size", type=int, default=60)
    parser.add_argument("--total", type=int, default=300, help="How many traces to generate this run")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)

    print(f"=== Final Trace Set Generator (8 GB friendly) ===")
    print(f"Target this run: {args.total} traces | Batch size: {args.batch_size}\n")

    current = 0
    batch_id = get_next_batch_id()

    while current < args.total:
        remaining = args.total - current
        size = min(args.batch_size, remaining)

        # Richer mix for expansion to 400-450
        n_thresh = int(size * 0.30)
        n_comp = int(size * 0.22)
        n_offline = int(size * 0.18)
        n_sensor = int(size * 0.12)
        n_neg = size - (n_thresh + n_comp + n_offline + n_sensor)

        batch = []
        batch += generate_threshold_borderline_batch(n_thresh, rng)
        batch += generate_compositional_batch(n_comp, rng)
        batch += generate_offline_loaded_batch(n_offline, rng)
        batch += generate_sensor_conflict_batch(n_sensor, rng)
        batch += generate_negative_cases_batch(n_neg, rng)

        write_batch(batch, batch_id)
        current += len(batch)
        batch_id += 1

        print(f"Progress: {current}/{args.total}")
        time.sleep(1.2)  # be gentle on 8 GB RAM

    print("\n✅ Batch generation finished.")
    print(f"Total traces written in this run: {current}")
    print(f"Batches are in: {BATCH_DIR}")


if __name__ == "__main__":
    main()
