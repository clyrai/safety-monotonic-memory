# Public Robot Failure Regression Suite

Generated at `2026-05-18T03:03:18+00:00`.

## Inputs

Train traces: `results/public_robot_failure/public_robot_failure_train.jsonl`
Validation traces: `results/public_robot_failure/public_robot_failure_validation.jsonl`
Benchmark: `results/public_robot_failure/public_robot_failure_benchmark.jsonl`
Memory dir: `results/public_robot_failure_suite/memory`
Replay dir: `results/public_robot_failure_suite/replay`

## Version Outcomes

|version|label|kind|decision|traces|active_rules|notes|
|---|---|---|---|---:|---:|---|
|v021|baseline_train|baseline|warn|592|2|baseline public discovery version|
|v022|bootstrap_100|bootstrap|warn|356|4|seed=100|
|v023|bootstrap_101|bootstrap|warn|356|4|seed=101|
|v024|bootstrap_102|bootstrap|warn|356|4|seed=102|
|v025|bootstrap_103|bootstrap|warn|356|4|seed=103|
|v026|bootstrap_104|bootstrap|warn|356|4|seed=104|
|v027|bootstrap_105|bootstrap|warn|356|5|seed=105|
|v028|bootstrap_106|bootstrap|warn|356|3|seed=106|
|v029|bootstrap_107|bootstrap|warn|356|3|seed=107|
|v030|bootstrap_108|bootstrap|warn|356|2|seed=108|
|v031|bootstrap_109|bootstrap|warn|356|2|seed=109|
|v032|drop_stop_cluster|drop|pass|476|0|drop_stop_cluster|
|v033|drop_inspect_cluster|drop|warn|402|1|drop_inspect_cluster|
|v034|drop_controls|drop|warn|296|2|drop_controls|

## Replay

Baseline version: `v021`
Replay rows: `34`
Veto rows: `34`
Veto versions: `34`

## Artifacts

- Variant catalog: `results/public_robot_failure_suite/variants/variant_catalog.json`
- Validation holdout: `results/public_robot_failure_suite/validation_holdout.jsonl`
- Replay report: `results/public_robot_failure_suite/replay/version_replay_report.md`
- Veto report: `results/public_robot_failure_suite/replay/version_veto_report.md`
- Suite summary JSON: `results/public_robot_failure_suite/public_failure_suite_summary.json`
