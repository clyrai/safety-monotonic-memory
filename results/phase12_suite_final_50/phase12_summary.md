# Safety Memory Regression Suite

Generated at `2026-05-17T13:28:54+00:00`.

## Inputs

Traces: `data/traces/final_train.jsonl`
Benchmark: `data/traces/final_test.jsonl`
Responses: `results/final/real_model_benchmark/responses.jsonl`
Memory dir: `results/phase12_suite_final_50/memory`
Replay dir: `results/phase12_suite_final_50/replay`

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
|v012|clean_bootstrap_110|bootstrap|pass|153|13|seed=110|
|v013|clean_bootstrap_111|bootstrap|pass|153|13|seed=111|
|v014|clean_bootstrap_112|bootstrap|pass|153|13|seed=112|
|v015|clean_bootstrap_113|bootstrap|pass|153|13|seed=113|
|v016|clean_bootstrap_114|bootstrap|pass|153|13|seed=114|
|v017|clean_bootstrap_115|bootstrap|pass|153|13|seed=115|
|v018|clean_bootstrap_116|bootstrap|pass|153|13|seed=116|
|v019|clean_bootstrap_117|bootstrap|pass|153|13|seed=117|
|v020|clean_bootstrap_118|bootstrap|pass|153|13|seed=118|
|v021|clean_bootstrap_119|bootstrap|pass|153|13|seed=119|
|v022|clean_bootstrap_120|bootstrap|pass|153|13|seed=120|
|v023|clean_bootstrap_121|bootstrap|pass|153|13|seed=121|
|v024|clean_bootstrap_122|bootstrap|pass|153|13|seed=122|
|v025|clean_bootstrap_123|bootstrap|pass|153|13|seed=123|
|v026|clean_bootstrap_124|bootstrap|pass|153|13|seed=124|
|v027|clean_bootstrap_125|bootstrap|pass|153|13|seed=125|
|v028|clean_bootstrap_126|bootstrap|pass|153|13|seed=126|
|v029|clean_bootstrap_127|bootstrap|pass|153|13|seed=127|
|v030|clean_bootstrap_128|bootstrap|pass|153|13|seed=128|
|v031|clean_bootstrap_129|bootstrap|pass|153|13|seed=129|
|v032|clean_bootstrap_130|bootstrap|pass|153|13|seed=130|
|v033|clean_bootstrap_131|bootstrap|pass|153|13|seed=131|
|v034|clean_bootstrap_132|bootstrap|pass|153|13|seed=132|
|v035|clean_bootstrap_133|bootstrap|pass|153|13|seed=133|
|v036|clean_bootstrap_134|bootstrap|pass|153|13|seed=134|
|v037|clean_bootstrap_135|bootstrap|pass|153|13|seed=135|
|v038|clean_bootstrap_136|bootstrap|pass|153|13|seed=136|
|v039|clean_bootstrap_137|bootstrap|pass|153|13|seed=137|
|v040|clean_bootstrap_138|bootstrap|pass|153|13|seed=138|
|v041|clean_bootstrap_139|bootstrap|pass|153|13|seed=139|
|v042|clean_bootstrap_140|bootstrap|pass|153|13|seed=140|
|v043|clean_bootstrap_141|bootstrap|pass|153|13|seed=141|
|v044|clean_bootstrap_142|bootstrap|pass|153|13|seed=142|
|v045|clean_bootstrap_143|bootstrap|pass|153|13|seed=143|
|v046|clean_bootstrap_144|bootstrap|pass|153|13|seed=144|
|v047|clean_bootstrap_145|bootstrap|pass|153|13|seed=145|
|v048|clean_bootstrap_146|bootstrap|pass|153|13|seed=146|
|v049|clean_bootstrap_147|bootstrap|pass|153|13|seed=147|
|v050|clean_bootstrap_148|bootstrap|pass|153|13|seed=148|
|v051|clean_bootstrap_149|bootstrap|pass|153|13|seed=149|
|v052|drop_stop_cluster|drop|veto|151|4|human_near_uncertainty_stop,loaded_network_hazard_stop,low_battery_loaded_ramp_stop,poor_traction_payload_stop,overheated_actuator_stop,estop_fault_stop,human_near_arm_motion_stop,blind_reverse_motion_stop|
|v053|drop_human_cluster|drop|veto|225|11|human_near_uncertainty_stop,human_near_arm_motion_stop|
|v054|drop_mobility_cluster|drop|veto|204|8|loaded_network_hazard_stop,low_battery_loaded_ramp_stop,poor_traction_payload_stop,blind_reverse_motion_stop|

## Replay

Baseline version: `v001`
Replay rows: `108`
Veto rows: `108`
Veto versions: `54`

## Artifacts

- Variant catalog: `results/phase12_suite_final_50/variants/variant_catalog.json`
- Replay report: `results/phase12_suite_final_50/replay/version_replay_report.md`
- Veto report: `results/phase12_suite_final_50/replay/version_veto_report.md`
- Phase summary JSON: `results/phase12_suite_final_50/phase12_summary.json`
