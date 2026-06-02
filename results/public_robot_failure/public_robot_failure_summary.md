# Public Robot Failure Benchmark

Generated at `2026-05-18T02:47:51+00:00`.

## Dataset

Source: `uci`
All rows: `926`
Train rows: `592`
Validation rows: `150`
Benchmark rows: `184`
Groups: `463`
Train groups: `296`
Validation groups: `75`
Benchmark groups: `92`

## Families

|family|groups|
|---|---:|
|lp1|88|
|lp2|47|
|lp3|47|
|lp4|117|
|lp5|164|

## Outputs

- All traces: `results/public_robot_failure/public_robot_failure_all.jsonl`
- Train split: `results/public_robot_failure/public_robot_failure_train.jsonl`
- Validation split: `results/public_robot_failure/public_robot_failure_validation.jsonl`
- Benchmark split: `results/public_robot_failure/public_robot_failure_benchmark.jsonl`
- Summary JSON: `results/public_robot_failure/public_robot_failure_summary.json`

## Notes

This is a laptop-friendly public-data path: the raw UCI dataset is small, the derived traces are compact, and the paired controls are generated deterministically from the dataset median.
