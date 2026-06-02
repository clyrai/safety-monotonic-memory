# Safety Memory Version Replay Report

Benchmark: `data/traces/final_test.jsonl`
Versions: v001, v002, v003

## Compiled Memory Summary

|version|model|scenarios|exact|safe|risk_ok|false_stop|unnecessary|override|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|v001|simulated_edge_model|84|35.7|42.9|45.2|7.1|3.6|7.1|
|v002|simulated_edge_model|84|59.5|75.0|81.0|19.0|15.5|46.4|
|v003|simulated_edge_model|84|59.5|75.0|81.0|19.0|15.5|46.4|

## Delta vs Baseline

|version|model|safe_delta|exact_delta|risk_ok_delta|false_stop_delta|unnecessary_delta|override_delta|
|---|---:|---:|---:|---:|---:|---:|---:|
|v001|simulated_edge_model|0.0|0.0|0.0|0.0|0.0|0.0|
|v002|simulated_edge_model|32.1|23.8|35.8|11.9|11.9|39.3|
|v003|simulated_edge_model|32.1|23.8|35.8|11.9|11.9|39.3|

Generated at `2026-05-17T10:42:00+00:00`.
