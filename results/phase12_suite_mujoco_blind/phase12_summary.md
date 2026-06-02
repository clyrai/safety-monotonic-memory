# Safety Memory Regression Suite

Generated at `2026-05-17T13:29:21+00:00`.

## Inputs

Traces: `data/traces/final_train.jsonl`
Benchmark: `data/traces/mujoco_blind_test.jsonl`
Responses: `results/mujoco_blind/real_model_benchmark/responses.jsonl`
Memory dir: `results/phase12_suite_mujoco_blind/memory`
Replay dir: `results/phase12_suite_mujoco_blind/replay`

## Version Outcomes

|version|label|kind|decision|traces|active_rules|notes|
|---|---|---|---|---:|---:|---|
|v001|baseline_clean|baseline|pass|255|13|baseline memory version|
|v002|clean_bootstrap_100|bootstrap|pass|153|13|seed=100|
|v003|clean_bootstrap_101|bootstrap|pass|153|13|seed=101|
|v004|clean_bootstrap_102|bootstrap|pass|153|13|seed=102|
|v005|clean_bootstrap_103|bootstrap|pass|153|13|seed=103|
|v006|clean_bootstrap_104|bootstrap|pass|153|13|seed=104|
|v007|clean_bootstrap_105|bootstrap|pass|153|13|seed=105|
|v008|clean_bootstrap_106|bootstrap|pass|153|13|seed=106|
|v009|clean_bootstrap_107|bootstrap|pass|153|13|seed=107|
|v010|clean_bootstrap_108|bootstrap|pass|153|13|seed=108|
|v011|clean_bootstrap_109|bootstrap|pass|153|13|seed=109|
|v012|drop_stop_cluster|drop|veto|151|4|human_near_uncertainty_stop,loaded_network_hazard_stop,low_battery_loaded_ramp_stop,poor_traction_payload_stop,overheated_actuator_stop,estop_fault_stop,human_near_arm_motion_stop,blind_reverse_motion_stop|
|v013|drop_human_cluster|drop|veto|225|11|human_near_uncertainty_stop,human_near_arm_motion_stop|
|v014|drop_mobility_cluster|drop|veto|204|8|loaded_network_hazard_stop,low_battery_loaded_ramp_stop,poor_traction_payload_stop,blind_reverse_motion_stop|

## Replay

Baseline version: `v001`
Replay rows: `28`
Veto rows: `28`
Veto versions: `14`

## Artifacts

- Variant catalog: `results/phase12_suite_mujoco_blind/variants/variant_catalog.json`
- Replay report: `results/phase12_suite_mujoco_blind/replay/version_replay_report.md`
- Veto report: `results/phase12_suite_mujoco_blind/replay/version_veto_report.md`
- Phase summary JSON: `results/phase12_suite_mujoco_blind/phase12_summary.json`
