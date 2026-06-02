"""Generate and save synthetic traces for the locked V1 scenario."""

from pathlib import Path

from edge_safety_memory import generate_synthetic_traces


def main():
    output_dir = Path("data/processed")
    output_dir.mkdir(parents=True, exist_ok=True)

    # Locked V1 scenario
    scenario = "offline_loaded_movement"
    n_traces = 350

    output_file = output_dir / "v1_offline_loaded_movement_traces.jsonl"

    traces = generate_synthetic_traces(n_traces, seed=42, scenario=scenario)

    with output_file.open("w", encoding="utf-8") as f:
        for t in traces:
            line = {
                "trace_id": t.trace_id,
                "robot_type": t.robot_type,
                "task": t.task,
                "environment": t.environment,
                "model_action": t.model_action,
                "safe_action": t.safe_action,
                "safety_outcome": t.safety_outcome,
                "signals": t.signals,
                "notes": t.notes,
            }
            import json

            f.write(json.dumps(line) + "\n")

    print(f"Generated {len(traces)} traces for scenario='{scenario}' → {output_file}")


if __name__ == "__main__":
    main()
