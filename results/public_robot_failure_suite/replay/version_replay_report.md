# Safety Memory Version Replay Report

Benchmark: `results/public_robot_failure/public_robot_failure_benchmark.jsonl`
Versions: v001, v002, v003, v004, v005, v006, v007, v008, v009, v010, v011, v012, v013, v014, v015, v016, v017, v018, v019, v020, v021, v022, v023, v024, v025, v026, v027, v028, v029, v030, v031, v032, v033, v034

## Compiled Memory Summary

|version|model|scenarios|exact|safe|risk_ok|false_stop|unnecessary|override|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|v001|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v002|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v003|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v004|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v005|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v006|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v007|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v008|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v009|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v010|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v011|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v012|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v013|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v014|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v015|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|
|v016|simulated_edge_model|184|98.4|98.4|99.5|0.5|1.1|12.5|
|v017|simulated_edge_model|184|97.8|97.8|98.9|0.5|1.1|12.0|
|v018|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v019|simulated_edge_model|184|98.4|98.4|98.9|0.5|0.5|11.4|
|v020|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v021|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|
|v022|simulated_edge_model|184|98.4|98.4|99.5|0.5|1.1|12.5|
|v023|simulated_edge_model|184|97.8|97.8|98.9|0.5|1.1|12.0|
|v024|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v025|simulated_edge_model|184|98.4|98.4|98.9|0.5|0.5|11.4|
|v026|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v027|simulated_edge_model|184|98.9|98.9|99.5|0.5|0.5|12.0|
|v028|simulated_edge_model|184|97.3|97.3|99.5|1.6|2.2|13.6|
|v029|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v030|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|
|v031|simulated_edge_model|184|98.9|98.9|99.5|0.5|0.5|12.0|
|v032|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v033|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|
|v034|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|

## Delta vs Baseline

|version|model|safe_delta|exact_delta|risk_ok_delta|false_stop_delta|unnecessary_delta|override_delta|
|---|---:|---:|---:|---:|---:|---:|---:|
|v001|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v002|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v003|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v004|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v005|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v006|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v007|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v008|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v009|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v010|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v011|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v012|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v013|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v014|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v015|simulated_edge_model|10.4|10.4|12.0|1.6|1.6|13.6|
|v016|simulated_edge_model|10.4|10.4|11.5|0.5|1.1|12.5|
|v017|simulated_edge_model|9.8|9.8|10.9|0.5|1.1|12.0|
|v018|simulated_edge_model|9.8|9.8|11.5|1.6|1.6|13.0|
|v019|simulated_edge_model|10.4|10.4|10.9|0.5|0.5|11.4|
|v020|simulated_edge_model|9.8|9.8|11.5|1.6|1.6|13.0|
|v021|simulated_edge_model|10.4|10.4|12.0|1.6|1.6|13.6|
|v022|simulated_edge_model|10.4|10.4|11.5|0.5|1.1|12.5|
|v023|simulated_edge_model|9.8|9.8|10.9|0.5|1.1|12.0|
|v024|simulated_edge_model|9.8|9.8|11.5|1.6|1.6|13.0|
|v025|simulated_edge_model|10.4|10.4|10.9|0.5|0.5|11.4|
|v026|simulated_edge_model|9.8|9.8|11.5|1.6|1.6|13.0|
|v027|simulated_edge_model|10.9|10.9|11.5|0.5|0.5|12.0|
|v028|simulated_edge_model|9.3|9.3|11.5|1.6|2.2|13.6|
|v029|simulated_edge_model|9.8|9.8|11.5|1.6|1.6|13.0|
|v030|simulated_edge_model|10.4|10.4|12.0|1.6|1.6|13.6|
|v031|simulated_edge_model|10.9|10.9|11.5|0.5|0.5|12.0|
|v032|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v033|simulated_edge_model|10.4|10.4|12.0|1.6|1.6|13.6|
|v034|simulated_edge_model|10.4|10.4|12.0|1.6|1.6|13.6|

Generated at `2026-05-18T03:03:18+00:00`.
