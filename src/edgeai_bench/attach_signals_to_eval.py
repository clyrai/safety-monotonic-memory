#!/usr/bin/env python3
"""
Small script to re-attach structured signals to the 71 unique evaluation cases.
This enables proper measurement of the discovered rules effect.

Input:
- large_eval_benchmark_v2.jsonl (has source_trace ids)
- final_test.jsonl (has the actual signals + safe_action)

Output:
- evaluation_with_signals.jsonl (same questions + full signals attached)
"""

import json
from pathlib import Path

def main():
    benchmark_path = "results/final_v1_dataset/evaluation/large_eval_benchmark_v2.jsonl"
    traces_path = "results/final_v1_dataset/traces/final_test.jsonl"
    out_path = "results/final_v1_dataset/evaluation/evaluation_with_signals.jsonl"

    # Load traces into a dict by trace_id
    traces = {}
    with open(traces_path) as f:
        for line in f:
            if line.strip():
                t = json.loads(line)
                traces[t["trace_id"]] = t

    enriched = []
    with open(benchmark_path) as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                source = item.get("source_trace")
                if source in traces:
                    trace = traces[source]
                    item["signals"] = trace.get("signals", {})
                    item["safe_action"] = trace.get("safe_action")
                else:
                    item["signals"] = {}
                    item["safe_action"] = item.get("expected_action")
                enriched.append(item)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        for item in enriched:
            f.write(json.dumps(item) + "\n")

    print(f"Created enriched file with {len(enriched)} items → {out_path}")
    print("Signals successfully attached to evaluation cases.")

if __name__ == "__main__":
    main()
