# Safety Memory Pipeline Summary

Generated at `2026-05-17T10:42:00+00:00`.

## Inputs

Traces: `data/traces/final_train.jsonl`
Benchmark: `data/traces/final_test.jsonl`
Memory dir: `results/smoke_safety_memory`
Replay out dir: `results/smoke_pipeline/replay`

## Memory Build

Version: `v003`
Learned rules: `8`
Active rules: `13`
Counterfactuals: `15`
Runtime: `15.062 ms`

## Replay

Versions: `v001, v002, v003`
Baseline: `v001`
Replay rows: `3`
Delta rows: `3`
Replay runtime: `22.037 ms`

## Artifacts

- Memory manifest: `results/smoke_safety_memory/manifest.json`
- Replay report: `results/smoke_pipeline/replay/version_replay_report.md`
- Pipeline JSON: `results/smoke_pipeline/pipeline_summary.json`
