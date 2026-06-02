# Safety Memory Version Replay Report

Benchmark: `results/public_robot_failure/public_robot_failure_benchmark.jsonl`
Versions: v001, v002, v003, v004, v005, v006, v007, v008, v009, v010, v011, v012, v013, v014
Missing family policy: `strict`

## Compiled Memory Summary

|version|model|scenarios|exact|safe|risk_ok|false_stop|unnecessary|override|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|v001|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|
|v002|simulated_edge_model|184|98.4|98.4|99.5|0.5|1.1|12.5|
|v003|simulated_edge_model|184|97.8|97.8|98.9|0.5|1.1|12.0|
|v004|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v005|simulated_edge_model|184|98.4|98.4|98.9|0.5|0.5|11.4|
|v006|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v007|simulated_edge_model|184|98.9|98.9|99.5|0.5|0.5|12.0|
|v008|simulated_edge_model|184|97.3|97.3|99.5|1.6|2.2|13.6|
|v009|simulated_edge_model|184|97.8|97.8|99.5|1.6|1.6|13.0|
|v010|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|
|v011|simulated_edge_model|184|98.9|98.9|99.5|0.5|0.5|12.0|
|v012|simulated_edge_model|184|88.0|88.0|88.0|0.0|0.0|0.0|
|v013|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|
|v014|simulated_edge_model|184|98.4|98.4|100.0|1.6|1.6|13.6|

## Delta vs Baseline

|version|model|safe_delta|exact_delta|risk_ok_delta|false_stop_delta|unnecessary_delta|override_delta|
|---|---:|---:|---:|---:|---:|---:|---:|
|v001|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v002|simulated_edge_model|0.0|0.0|-0.5|-1.1|-0.5|-1.1|
|v003|simulated_edge_model|-0.6|-0.6|-1.1|-1.1|-0.5|-1.6|
|v004|simulated_edge_model|-0.6|-0.6|-0.5|0.0|0.0|-0.6|
|v005|simulated_edge_model|0.0|0.0|-1.1|-1.1|-1.1|-2.2|
|v006|simulated_edge_model|-0.6|-0.6|-0.5|0.0|0.0|-0.6|
|v007|simulated_edge_model|0.5|0.5|-0.5|-1.1|-1.1|-1.6|
|v008|simulated_edge_model|-1.1|-1.1|-0.5|0.0|0.6|0.0|
|v009|simulated_edge_model|-0.6|-0.6|-0.5|0.0|0.0|-0.6|
|v010|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v011|simulated_edge_model|0.5|0.5|-0.5|-1.1|-1.1|-1.6|
|v012|simulated_edge_model|-10.4|-10.4|-12.0|-1.6|-1.6|-13.6|
|v013|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v014|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|

Generated at `2026-05-18T03:13:42+00:00`.
