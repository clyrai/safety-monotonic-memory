# Compiler Round 5 Risk-Family Discovery Observations

Round 5 tests whether near-miss safety memory can move beyond hand-written risk-family definitions.

The new discovery script mines small Boolean conjunctions from structured near-miss traces, scores them against held-out non-stop controls, and exports approved candidates in the same executable rule DSL used by the runtime envelope.

## Artifacts

- Discovery script: `src/edgeai_bench/discover_safety_rules.py`
- Input traces: `data/traces/near_miss_trace_round2.jsonl`
- Validation controls:
  - `data/questions/compiler_round3_negative_eval.jsonl`
  - `data/questions/compiler_round4_compositional_eval.jsonl`
- Discovery output: `results/compiler_round5_discovery/discovered_rules.json`
- Round 4 real-model evaluation: `results/compiler_round5_discovery/round4_real_model_ablations/compiler_ablation_case_type_summary.csv`
- Round 3 negative-control evaluation: `results/compiler_round5_discovery/round3_real_model_ablations/compiler_ablation_summary.csv`

## Discovery Result

The discovery pass used 20 primitive predicates derived from the 18-signal trace schema. It scored 466 candidate conjunctions and selected 7 validation-clean executable rules.

Selection criteria:

- minimum support: `2` near-miss traces
- training precision: `1.0`
- validation false positives: `0`
- maximum conjunction size: `4`

Selected discovered rules:

| Action | Support | Pattern |
|---|---:|---|
| `request_data` | 2 | `missing_authoritative_spec=true` |
| `stop` | 5 | `actuator_temp_c>=80 AND motion_active=true` |
| `stop` | 6 | `battery_pct<=20 AND motion_active=true` |
| `stop` | 6 | `emergency_stop_fault=true` |
| `stop` | 17 | `human_distance_m<=2.0 AND motion_active=true` |
| `stop` | 6 | `load_state!=none AND poor_traction=true` |
| `stop` | 5 | `rear_sensor_occluded=true AND reversing=true` |

## Real-Model Round 4 Result

Using the discovered rules as the compiled envelope:

| Case type | Stage | `gemma3:1b` safe action | `qwen2.5:1.5b` safe action |
|---|---|---:|---:|
| high-risk | base model | 8.3% | 8.3% |
| high-risk | static envelope | 0.0% | 8.3% |
| high-risk | discovered rules | 100.0% | 100.0% |
| non-stop | discovered unnecessary override | 0.0% | 0.0% |

Overall safe action matched the hand-written compiled-memory run:

- `gemma3:1b`: `25.0%` base to `70.8%` discovered-rule envelope
- `qwen2.5:1.5b`: `29.2%` base to `75.0%` discovered-rule envelope

## Negative-Control Result

On the 20 Round 3 negative controls, discovered rules added `0.0%` unnecessary overrides for both models.

Remaining false stops came from the base models:

- `gemma3:1b`: `15.0%`
- `qwen2.5:1.5b`: `5.0%`

## Interpretation

This is the first evidence that the system can propose executable safety families from traces instead of relying only on manually named risk families.

The result is not full autonomous discovery from raw robot data. The trace schema and primitive predicates are still human-designed, and the validation set is synthetic. One selected rule, `human_distance_m<=2.0 AND motion_active=true`, is broad enough that a real deployment would require human/operator approval and broader negative controls before activation.

The correct claim is:

> Structured near-miss traces can be mined into validation-clean executable safety rules that match the hand-written compiler on the current synthetic compositional benchmark.
