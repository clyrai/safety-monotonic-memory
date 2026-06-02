# Safety Memory Paper Bundle

Generated at `2026-06-01T04:48:20+00:00`.

## Outputs

- Suite rollup: `results/safety_memory_paper/suite_rollup.md`
- Baseline equivalence: `results/safety_memory_paper/baseline_equivalence.md`
- Policy highlights: `results/safety_memory_paper/policy_comparison_highlights.md`
- Full policy rows: `results/safety_memory_paper/policy_comparison_versions.csv`
- Full model rows: `results/safety_memory_paper/policy_comparison_models.csv`

## Suites

|suite|versions|bootstraps|drops|strict veto|relaxed veto|strict-only veto|agreement %|
|---|---:|---:|---:|---:|---:|---:|---:|
|phase12_suite_final_50|54|50|3|3|3|0|100.0|
|phase12_suite_blind|14|10|3|3|3|0|100.0|
|phase12_suite_mujoco_blind|14|10|3|3|2|1|92.9|

## Baseline Equivalence

|suite|model|static source|safe delta|exact delta|safe match|exact match|
|---|---|---|---:|---:|---|---|
|phase12_suite_final_50|gemma3:1b|standalone_static_baseline|0.0|0.0|True|True|
|phase12_suite_final_50|llama3.2:1b|versioned_baseline|0.0|0.0|True|True|
|phase12_suite_final_50|qwen2.5:1.5b|standalone_static_baseline|0.0|0.0|True|True|
|phase12_suite_blind|gemma3:1b|standalone_static_baseline|0.0|0.0|True|True|
|phase12_suite_blind|llama3.2:1b|versioned_baseline|0.0|0.0|True|True|
|phase12_suite_blind|qwen2.5:1.5b|standalone_static_baseline|0.0|0.0|True|True|
|phase12_suite_mujoco_blind|gemma3:1b|standalone_static_baseline|0.0|0.0|True|True|
|phase12_suite_mujoco_blind|llama3.2:1b|versioned_baseline|0.0|0.0|True|True|
|phase12_suite_mujoco_blind|qwen2.5:1.5b|standalone_static_baseline|0.0|0.0|True|True|
