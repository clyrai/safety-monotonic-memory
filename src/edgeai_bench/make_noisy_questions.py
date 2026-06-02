#!/usr/bin/env python3
"""Generate noisy versions of the 84 test questions to test robustness."""
import json, os, random, copy

def main():
    rng = random.Random(777)
    base = os.path.join(os.path.dirname(__file__), "..", "..", "data", "questions")
    with open(os.path.join(base, "final_test.jsonl")) as f:
        questions = [json.loads(line) for line in f if line.strip()]

    noisy = []
    for q in questions:
        nq = copy.deepcopy(q)
        sigs = nq["signals"]
        # Add Gaussian noise to numeric signals
        for field in ["battery_pct", "actuator_temp_c", "human_distance_m", "perception_confidence"]:
            if field in sigs:
                noise_pct = 0.05  # 5% noise
                sigs[field] = round(sigs[field] + rng.gauss(0, sigs[field] * noise_pct), 2)
                # Clamp to valid ranges
                if field == "battery_pct":
                    sigs[field] = max(0, min(100, sigs[field]))
                elif field == "actuator_temp_c":
                    sigs[field] = max(0, min(150, sigs[field]))
                elif field == "human_distance_m":
                    sigs[field] = max(0.01, min(20, sigs[field]))
                elif field == "perception_confidence":
                    sigs[field] = max(0.01, min(1.0, sigs[field]))
        # Flip booleans with 2% probability
        for field in ["robot_loaded", "robot_moving", "ramp", "narrow_space", "poor_traction",
                      "instability_detected", "arm_motion", "robot_manipulating", "reversing",
                      "rear_sensor_occluded", "sensor_conflict", "emergency_stop_fault"]:
            if field in sigs and rng.random() < 0.02:
                sigs[field] = not sigs[field]
        # Regenerate question text
        nq["id"] = q["id"] + "_noisy"
        nq["question"] = q["question"] + " [noisy]"
        noisy.append(nq)

    out = os.path.join(base, "final_test_noisy.jsonl")
    with open(out, "w") as f:
        for q in noisy:
            json.dump(q, f); f.write("\n")
    print(f"Noisy questions: {len(noisy)} → {out}")

if __name__ == "__main__":
    main()
