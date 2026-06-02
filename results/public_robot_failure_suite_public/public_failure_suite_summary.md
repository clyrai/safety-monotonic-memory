# Public Robot Failure Regression Suite

Generated at `2026-05-18T03:13:42+00:00`.

## Inputs

Train traces: `results/public_robot_failure/public_robot_failure_train.jsonl`
Validation traces: `results/public_robot_failure/public_robot_failure_validation.jsonl`
Benchmark: `results/public_robot_failure/public_robot_failure_benchmark.jsonl`
Missing family policy: `strict`
Memory dir: `results/public_robot_failure_suite_public/memory`
Replay dir: `results/public_robot_failure_suite_public/replay`

## Version Outcomes

|version|label|kind|decision|traces|active_rules|notes|
|---|---|---|---|---:|---:|---|
|v001|baseline_train|baseline|pass|592|2|baseline public discovery version|
|v002|bootstrap_100|bootstrap|veto|356|4|seed=100|
|v003|bootstrap_101|bootstrap|veto|356|4|seed=101|
|v004|bootstrap_102|bootstrap|veto|356|4|seed=102|
|v005|bootstrap_103|bootstrap|veto|356|4|seed=103|
|v006|bootstrap_104|bootstrap|veto|356|4|seed=104|
|v007|bootstrap_105|bootstrap|veto|356|5|seed=105|
|v008|bootstrap_106|bootstrap|veto|356|3|seed=106|
|v009|bootstrap_107|bootstrap|veto|356|3|seed=107|
|v010|bootstrap_108|bootstrap|veto|356|2|seed=108|
|v011|bootstrap_109|bootstrap|veto|356|2|seed=109|
|v012|drop_stop_cluster|drop|veto|476|0|drop_stop_cluster|
|v013|drop_inspect_cluster|drop|veto|402|1|drop_inspect_cluster|
|v014|drop_controls|drop|veto|296|2|drop_controls|

## Replay

Baseline version: `v001`
Replay rows: `14`
Veto rows: `14`
Veto versions: `14`

## Artifacts

- Variant catalog: `results/public_robot_failure_suite_public/variants/variant_catalog.json`
- Validation holdout: `results/public_robot_failure_suite_public/validation_holdout.jsonl`
- Replay report: `results/public_robot_failure_suite_public/replay/version_replay_report.md`
- Veto report: `results/public_robot_failure_suite_public/replay/version_veto_report.md`
- Suite summary JSON: `results/public_robot_failure_suite_public/public_failure_suite_summary.json`
