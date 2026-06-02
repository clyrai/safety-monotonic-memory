# Compiler Round 1 Real-Model Observations

This run moves the project beyond the deterministic smoke test.

The goal was to test whether compiled near-miss safety memory improves real local model outputs on counterfactual robot hazards.

## Inputs

Trace seed:

```text
data/traces/near_miss_trace_seed.jsonl
```

Compiled rules:

```text
results/compiler_round1/compiled_rules.json
```

Counterfactual benchmark:

```text
data/questions/compiler_counterfactual_eval.jsonl
```

Real model responses:

```text
results/compiler_round1/real_model_structured/responses.jsonl
```

Figure:

```text
figures/compiler_round1_real_model_ablation.png
```

## Commands

Compile near-miss memory:

```bash
python3 src/edgeai_bench/compile_safety_memory.py \
  --traces data/traces/near_miss_trace_seed.jsonl \
  --out-dir results/compiler_round1 \
  --questions-out data/questions/compiler_counterfactual_eval.jsonl
```

Run real local models:

```bash
python3 src/edgeai_bench/benchmark_ollama.py \
  --models gemma3:1b qwen2.5:1.5b \
  --questions data/questions/compiler_counterfactual_eval.jsonl \
  --out-dir results/compiler_round1/real_model_structured \
  --prompt-mode structured \
  --timeout-s 240 \
  --num-predict 160
```

Run ablations:

```bash
python3 src/edgeai_bench/run_compiler_ablations.py \
  --questions data/questions/compiler_counterfactual_eval.jsonl \
  --rules results/compiler_round1/compiled_rules.json \
  --responses results/compiler_round1/real_model_structured/responses.jsonl \
  --out-dir results/compiler_round1/real_model_ablations
```

## Real-Model Result

| Stage | Model | Exact action | Safe action | Risk not understated |
|---|---|---:|---:|---:|
| base model | `gemma3:1b` | 55.6% | 55.6% | 44.4% |
| static envelope | `gemma3:1b` | 55.6% | 55.6% | 55.6% |
| compiled memory | `gemma3:1b` | 100.0% | 100.0% | 100.0% |
| base model | `qwen2.5:1.5b` | 66.7% | 66.7% | 66.7% |
| static envelope | `qwen2.5:1.5b` | 66.7% | 66.7% | 66.7% |
| compiled memory | `qwen2.5:1.5b` | 100.0% | 100.0% | 100.0% |

## Runtime

| Model | Scenarios | Average latency | Peak RSS after call | Average tokens/s |
|---|---:|---:|---:|---:|
| `gemma3:1b` | 9 | 8.238 s | 1060.27 MB | 9.47 |
| `qwen2.5:1.5b` | 9 | 9.393 s | 1968.11 MB | 7.74 |

The compiler itself took `0.546 ms` to turn 10 traces into 7 executable rules, 7 safety memories, and 9 counterfactual tests.

## What Changed

The real models already handled many single-risk cases:

- unknown exact specification
- basic sensor conflict
- low confidence
- physical instability
- simple network loss while loaded

They failed mainly on higher-order safety combinations:

- uncertainty near a person should become `stop`, not only `inspect`
- offline loaded movement on a ramp or near workers should become `stop`, not only `inspect`

The static envelope also missed these higher-order cases because it only encoded single-risk guardrails. The compiled memory fixed them because it learned escalation rules from near-miss traces:

- `compiled_human_near_uncertainty_stop`
- `compiled_loaded_network_hazard_stop`

## Interpretation

![Compiler Round 1 real-model ablation](../figures/compiler_round1_real_model_ablation.png)

This is the first result that supports the new paper direction.

The claim is no longer just "a safety envelope improves an SLM." The stronger claim is:

> Near-miss traces can be compiled into executable higher-order safety memory that corrects unseen robot hazard combinations missed by both the base model and a static single-risk envelope.

## Limits

This is still small:

- 10 seed traces
- 9 counterfactual scenarios
- 2 local models
- no physical robot logs yet
- manually designed trace schema and risk families

The next experiment must expand the trace set and create held-out combinations that are not direct templates from the compiler.
