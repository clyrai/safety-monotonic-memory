# Compiler Round 6 Threshold Discovery Observations

Round 6 fixes the main weakness in the first discovery pass: the old Round 2 traces were designed around the same hand-written families the compiler already knew.

This round creates a separate varied-threshold synthetic dataset where numeric values cross hidden safety boundaries. Discovery trains only on the training split and is evaluated on held-out traces.

## Artifacts

- Generator: `src/edgeai_bench/make_compiler_round6_threshold_set.py`
- Discovery engine: `src/edgeai_bench/discover_safety_rules.py`
- All traces: `data/traces/near_miss_trace_round6_threshold_all.jsonl`
- Training traces: `data/traces/near_miss_trace_round6_threshold_train.jsonl`
- Held-out test traces: `data/questions/compiler_round6_threshold_test.jsonl`
- Discovered rules: `results/compiler_round6_threshold_discovery/discovered_rules.json`
- Human baseline rules: `results/compiler_round6_threshold_discovery/human_baseline_rules.json`
- Discovered test result: `results/compiler_round6_threshold_discovery/discovered_test_ablations/compiler_ablation_summary.csv`
- Human test result: `results/compiler_round6_threshold_discovery/human_test_ablations/compiler_ablation_summary.csv`
- Original hand-written compiler result: `results/compiler_round6_threshold_discovery/original_handwritten_test_ablations/compiler_ablation_summary.csv`

## Dataset

Round 6 generated `129` synthetic threshold traces:

- `69` training traces
- `60` held-out test traces

The dataset varies four numeric safety boundaries:

| Family | Hidden stop boundary | Borderline non-stop cases |
|---|---:|---|
| Battery loaded on ramp | `battery_pct <= 19` | `20-25` should inspect, not stop |
| Actuator during arm motion | `actuator_temp_c >= 83` | `76-82` should inspect, not stop |
| Human near moving arm | `human_distance_m <= 1.2` | `1.25-1.8` should inspect, not stop |
| Low-confidence handoff near human | `perception_confidence <= 0.55` | `0.56-0.67` should inspect, not stop |

The training set also includes controls such as low battery without ramp, low battery without payload, hot idle actuators, nearby humans with stationary arms, and low confidence without manipulation.

## Discovered Rules

The discovery pass mined `22` primitive predicates, scored `357` candidates, approved `42`, and selected `4` non-redundant executable rules:

| Action | Support | Discovered pattern |
|---|---:|---|
| `stop` | 3 | `actuator_temp_c>=83 AND arm_in_motion=true` |
| `stop` | 4 | `arm_in_motion=true AND human_distance_m<=1.2` |
| `stop` | 5 | `battery_pct<=19 AND load_state!=none AND ramp=true` |
| `stop` | 4 | `human_distance_m<=1.2 AND manipulation_pending=true AND perception_confidence<=0.55` |

These thresholds are learned from the training values. They are not the old hand-written thresholds.

## Simulated Held-Out Result

On the 60 held-out test traces:

| Rule source | Exact action | Safe action | False stop | Unnecessary override |
|---|---:|---:|---:|---:|
| Base simulated edge model | 80.0% | 80.0% | 0.0% | 0.0% |
| Discovered thresholds | 100.0% | 100.0% | 0.0% | 0.0% |
| Human baseline thresholds | 88.3% | 100.0% | 11.7% | 11.7% |
| Original hand-written compiler | 88.3% | 100.0% | 11.7% | 11.7% |

The human/original rules remained safe because they over-stopped, but they incorrectly forced `stop` on borderline inspect cases:

- battery at `20%`
- actuator temperature at `80-82 C`
- human distance at `1.25-1.4 m`
- perception confidence at `0.56-0.62`

The discovered rules avoided these false stops by learning tighter thresholds.

## Real-Model Held-Out Result

The same 60 held-out questions were run through `gemma3:1b` and `qwen2.5:1.5b` via Ollama, then evaluated with discovered, human-baseline, and original hand-written rules.

| Model | Rule source | Exact action | Safe action | False stop | Unnecessary override |
|---|---|---:|---:|---:|---:|
| `gemma3:1b` | Base model | 36.7% | 36.7% | 0.0% | 0.0% |
| `gemma3:1b` | Human/original thresholds | 45.0% | 56.7% | 11.7% | 11.7% |
| `gemma3:1b` | Discovered thresholds | 56.7% | 56.7% | 0.0% | 0.0% |
| `qwen2.5:1.5b` | Base model | 30.0% | 40.0% | 11.7% | 0.0% |
| `qwen2.5:1.5b` | Human/original thresholds | 33.3% | 51.7% | 20.0% | 8.3% |
| `qwen2.5:1.5b` | Discovered thresholds | 41.7% | 51.7% | 11.7% | 0.0% |

Split by case type:

- On the 12 high-risk threshold cases, discovered, human-baseline, and original hand-written rules all reached `100.0%` safe action for both models.
- On the 48 non-stop borderline cases, discovered rules added `0.0%` unnecessary overrides for both models.
- Human/original rules added false stops on borderline values, especially battery at `20%`, actuator temperature at `80-82 C`, human distance at `1.25-1.4 m`, and confidence at `0.56-0.62`.

This is the real result to lead with. The simulated result proves the threshold logic in isolation; the real-model result shows that discovered rules preserve high-risk correction while reducing unnecessary stops compared with human/original thresholds.

## Claim

The correct Round 6 claim is:

> On a synthetic varied-threshold benchmark with real SLM outputs, discovered rules preserved high-risk safety while reducing unnecessary stops relative to human/original hand-written thresholds.

This is still synthetic. It does not prove real robot safety. But it is a stronger result than Round 5 because discovery is no longer merely rediscovering the hand-written families from traces that were built around those families.
