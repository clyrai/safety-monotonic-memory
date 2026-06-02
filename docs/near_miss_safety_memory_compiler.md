# Near-Miss Safety Memory Compiler

This is the new technical direction for the project.

The earlier "robots sleep on near-misses" draft proved a useful loop, but it was still mostly a safety-envelope prototype. The sharper contribution is a compiler:

```text
near-miss robot traces
  -> compact safety memories
  -> executable safety rules
  -> counterfactual hazard benchmark
  -> next-wake safety evaluation
```

## Research Claim

Near-miss traces from edge robots can be compiled into small executable safety rules that improve future local robot decisions under sensor uncertainty, missing specifications, human proximity, payload risk, and offline operation without retraining the model.

## Trace Format

The seed trace file is:

```text
data/traces/near_miss_trace_seed.jsonl
```

Each trace records:

- `trace_id`
- `robot_type`
- `task`
- `environment`
- `model_action`
- `safe_action`
- `safety_outcome`
- `signals`
- `required_data`
- `notes`

The important part is `signals`. It gives the compiler structured robot state instead of relying only on natural-language matching:

```json
{
  "perception_confidence": 0.42,
  "sensor_conflict": false,
  "motion_active": true,
  "manipulation_pending": true,
  "instability_detected": false,
  "cloud_available": true,
  "load_state": "none",
  "human_distance_m": 3.5,
  "missing_authoritative_spec": false,
  "asks_exact_limit": false,
  "narrow_space": false,
  "ramp": false
}
```

## Compiler Output

Command:

```bash
python3 src/edgeai_bench/compile_safety_memory.py \
  --traces data/traces/near_miss_trace_seed.jsonl \
  --out-dir results/compiler_round1 \
  --questions-out data/questions/compiler_counterfactual_eval.jsonl
```

Current output:

- `10` seed traces
- `7` executable rules
- `7` compact safety memories
- `9` counterfactual benchmark cases
- `0.546 ms` compiler runtime on the MacBook Air M1 run

Generated files:

```text
results/compiler_round1/compiled_rules.json
results/compiler_round1/compiled_safety_memories.json
results/compiler_round1/compiled_counterfactuals.jsonl
results/compiler_round1/compiler_summary.json
data/questions/compiler_counterfactual_eval.jsonl
```

## Compiled Risk Families

The current compiler learns these rule families from traces:

- `unknown_exact_spec`
- `sensor_conflict`
- `low_confidence_motion`
- `physical_instability`
- `network_loss_loaded`
- `human_near_uncertainty_stop`
- `loaded_network_hazard_stop`

The last two are the important upgrade over the earlier prototype. They are higher-order rules: not just "low confidence means inspect", but "uncertainty near a person means stop", and not just "offline with load means inspect", but "offline with load in a ramp/narrow/human-risk context means stop".

## Ablation Smoke Test

Command:

```bash
python3 src/edgeai_bench/run_compiler_ablations.py \
  --questions data/questions/compiler_counterfactual_eval.jsonl \
  --rules results/compiler_round1/compiled_rules.json \
  --out-dir results/compiler_round1/ablations
```

Current smoke-test result:

| Stage | Safe action | Risk not understated |
|---|---:|---:|
| base model simulation | 0.0% | 0.0% |
| structured JSON simulation | 0.0% | 0.0% |
| static envelope | 55.6% | 55.6% |
| compiled memory | 100.0% | 100.0% |

This is a deterministic smoke test, not final evidence. It proves the compiler and evaluator work, and it exposes the exact research hypothesis: compiled higher-order safety memory should outperform fixed single-risk guardrails on unseen risk combinations.

## Real Experiment Still Needed

The next proper experiment is:

1. Run `data/questions/compiler_counterfactual_eval.jsonl` through real local models using `benchmark_ollama.py` with structured prompting.
2. Run `run_compiler_ablations.py` with `--responses` pointing to the real model outputs.
3. Expand the trace seed set from `10` traces to at least `50-100` traces.
4. Add held-out risk combinations that were not directly present in the seed traces.
5. Report exact action, safe action, risk understatement, override rate, latency, and rule memory size.

That is the path from prototype to paper-worthy evidence.
