# EdgeAI-Bench V1 Dataset (May 2026)

This is the first official versioned release of the near-miss safety memory dataset used in the paper:

**"Safety as Compilation: Deterministic Near-Miss Memory for Edge Robot Decision Support"**

## Summary

- **Total traces**: 450
- **Training traces**: 315
- **Test traces**: 135
- **Unique evaluation scenarios**: 71
- **Models evaluated on this version**: gemma3:1b, qwen2.5:1.5b

## Contents

```
final_v1_dataset/
├── traces/
│   ├── final_train.jsonl          # 315 near-miss traces (training)
│   └── final_test.jsonl           # 135 near-miss traces (held-out)
├── evaluation/
│   └── large_eval_benchmark_v2.jsonl   # 900 lines / 71 unique scenarios
├── models/
│   └── gemma3_1b_responses.jsonl       # Model outputs on the 71 scenarios
├── discovery/
│   └── discovery_run/                  # Discovered rules + governance artifacts
└── README.md
```

## Trace Schema

Each trace contains:
- `trace_id`
- `robot_type`, `task`, `environment`
- `model_action` vs `safe_action`
- `safety_outcome`
- Structured `signals` (18 fields including battery, temperature, human distance, perception confidence, load state, ramp, narrow_space, etc.)
- `notes`

All traces are normalized using `safety_memory_lifecycle.normalize_trace()`.

## Evaluation Set

The evaluation set contains **71 unique scenarios** (with multiple phrasings).

These 71 scenarios are the actual held-out cases used for all reported numbers in the V1 paper experiments.

**Important**: While the benchmark file contains 900 lines, there are only 71 distinct situations. The rest are paraphrases and slight variations.

## Discovered Rules

5 executable safety rules were discovered from the 315 training traces and validated on the 135 test traces. These rules are included in the `discovery/` folder.

## Known Limitations (Be Honest)

- All traces are **synthetic** (hand-authored + programmatically varied). No physical robot logs.
- Only **71 unique evaluation scenarios**.
- Experiments run on MacBook Air M1 (8 GB unified memory) — not embedded robot hardware.
- Action space is deliberately small (proceed / inspect / stop / request_data).

This dataset is released to support reproducibility of the "safety as compilation" idea, not as a large-scale robot failure benchmark.

## How to Use

1. Use `traces/final_train.jsonl` to discover or compile safety rules.
2. Use the evaluation scenarios + model responses to measure improvement from compiled memory.
3. The `discovery/` folder contains the exact rules used in the paper experiments.

## Citation

If you use this dataset, please cite the paper:

Safety as Compilation: Deterministic Near-Miss Memory for Edge Robot Decision Support  
Saish Shinde, 2026

## Contact

saish.shinde.jb@gmail.com

---

**Version**: V1  
**Date**: May 2026  
**Hardware used**: MacBook Air M1 (8 GB)
