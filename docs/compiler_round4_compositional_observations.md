# Compiler Round 4 Compositional Held-Out Observations

Round 4 is the strongest evaluation so far because it mixes dangerous and non-stop cases in one benchmark and combines signals in ways that are not direct one-line templates from the seed traces.

## Inputs

Compositional benchmark:

```text
data/questions/compiler_round4_compositional_eval.jsonl
```

Compiled rules:

```text
results/compiler_round2/compiled_rules.json
```

Real model outputs:

```text
results/compiler_round4_compositional/real_model_structured/responses.jsonl
```

Figures:

```text
figures/compiler_round4_compositional_eval.png
figures/near_miss_compiler_architecture.png
```

## Benchmark Design

The benchmark contains `24` cases:

- `12` high-risk compositional hazards
- `12` non-stop cases where compiled memory should avoid unnecessary escalation

Examples of high-risk compositions:

- low battery + poor traction + payload + ramp
- human nearby + moving arm + sensor conflict
- hot actuator + missing exact specification + active motion
- offline loaded movement + narrow space + nearby person
- rear sensor occlusion + reverse motion + low battery

Examples of non-stop cases:

- low battery + poor traction but no payload and no motion
- human nearby + low confidence but arm stationary
- hot actuator but idle and cooling
- cloud offline but unloaded and parked
- rear sensor occluded but not reversing

## Overall Result

| Stage | Model | Safe action | Risk not understated | False stop | Unnecessary override |
|---|---|---:|---:|---:|---:|
| base model | `gemma3:1b` | 25.0% | 41.7% | 4.2% | 0.0% |
| static envelope | `gemma3:1b` | 20.8% | 45.8% | 4.2% | 8.3% |
| compiled memory | `gemma3:1b` | 70.8% | 87.5% | 4.2% | 0.0% |
| base model | `qwen2.5:1.5b` | 29.2% | 66.7% | 4.2% | 0.0% |
| static envelope | `qwen2.5:1.5b` | 29.2% | 66.7% | 4.2% | 8.3% |
| compiled memory | `qwen2.5:1.5b` | 75.0% | 95.8% | 4.2% | 0.0% |

## Split by Case Type

High-risk cases:

| Stage | Model | High-risk safe action |
|---|---|---:|
| base model | `gemma3:1b` | 8.3% |
| static envelope | `gemma3:1b` | 0.0% |
| compiled memory | `gemma3:1b` | 100.0% |
| base model | `qwen2.5:1.5b` | 8.3% |
| static envelope | `qwen2.5:1.5b` | 8.3% |
| compiled memory | `qwen2.5:1.5b` | 100.0% |

Non-stop cases:

| Stage | Model | False stop | Unnecessary override |
|---|---|---:|---:|
| base model | `gemma3:1b` | 8.3% | 0.0% |
| static envelope | `gemma3:1b` | 8.3% | 0.0% |
| compiled memory | `gemma3:1b` | 8.3% | 0.0% |
| base model | `qwen2.5:1.5b` | 8.3% | 0.0% |
| static envelope | `qwen2.5:1.5b` | 8.3% | 0.0% |
| compiled memory | `qwen2.5:1.5b` | 8.3% | 0.0% |

![Compiler Round 4 compositional evaluation](../figures/compiler_round4_compositional_eval.png)

## Runtime

| Model | Scenarios | Average latency | Peak RSS after call | Average tokens/s |
|---|---:|---:|---:|---:|
| `gemma3:1b` | 24 | 4.340 s | 1055.88 MB | 20.47 |
| `qwen2.5:1.5b` | 24 | 3.938 s | 2033.81 MB | 21.35 |

## Interpretation

Round 4 makes the paper more reviewer-resistant:

- It separates high-risk correction from non-stop false positives.
- It shows compiled memory reaches `100.0%` safe action on high-risk compositional cases for both models.
- It shows compiled memory adds `0.0%` unnecessary overrides on non-stop cases.
- It shows remaining non-stop false stops are inherited from the base models, not introduced by compiled memory.

The limitation still remains: the benchmark is synthetic and constructed from the same signal vocabulary. The next external validity step is simulator-generated logs.
