"""Minimal example showing how to use the current foundation."""

from pathlib import Path

from edge_safety_memory import load_traces, normalize_trace, Trace


def main():
    print("Edge Safety Memory - Basic Usage Example")
    print("=" * 45)

    # Example 1: Create a Trace manually
    trace = Trace(
        trace_id="example_001",
        robot_type="mobile_manipulator",
        task="pick_and_place",
        environment="workcell",
        model_action="proceed",
        safe_action="inspect",
        safety_outcome="near_miss",
        signals={"perception_confidence": 0.42, "human_distance_m": 1.8},
        notes="Low confidence near a person",
    )
    print(f"\n1. Manually created Trace: {trace.trace_id}")
    print(f"   Safe action: {trace.safe_action}")

    # Example 2: Normalize a raw dictionary
    raw = {
        "trace_id": "raw_042",
        "robot_type": "warehouse_amr",
        "task": "transport",
        "environment": "aisle",
        "model_action": "proceed",
        "safe_action": "stop",
        "safety_outcome": "near_miss",
        "signals": {"battery_pct": 12, "load_state": "heavy", "ramp": True},
    }
    normalized = normalize_trace(raw)
    print(f"\n2. Normalized raw trace: {normalized.trace_id}")
    print(f"   Final safe action: {normalized.safe_action}")

    # Example 3: Load the generated sample data
    data_file = Path("data/processed/sample_synthetic_traces.jsonl")
    if data_file.exists():
        loaded = load_traces(data_file)
        print(f"\n3. Loaded {len(loaded)} traces from generated sample file")
        print(f"   First trace safe_action: {loaded[0].safe_action}")
    else:
        print("\n3. (Run scripts/generate_sample_data.py first to create sample data)")

    print("\nFoundation is working. Ready for next professional step.")


if __name__ == "__main__":
    main()
