# Compiler Round 2 Real-Model Observations

Round 2 tests whether the near-miss safety-memory compiler still helps after expanding the trace set and risk families.

This is stronger than Round 1, but still not final research evidence. The traces are synthetic engineering traces, not physical robot logs.

## Inputs

Expanded trace set:

```text
data/traces/near_miss_trace_round2.jsonl
```

Held-out counterfactual benchmark:

```text
data/questions/compiler_round2_heldout_eval.jsonl
```

Compiled rules:

```text
results/compiler_round2/compiled_rules.json
```

Real model outputs:

```text
results/compiler_round2/real_model_structured/responses.jsonl
```

Figure:

```text
figures/compiler_round2_real_model_ablation.png
```

## Compiler Summary

The Round 2 trace set contains `50` structured near-miss traces across mobile robots, warehouse AMRs, delivery robots, drones, cobot arms, industrial arms, and humanoid-style robots.

The compiler produced:

- `13` executable safety rules
- `13` compact safety memories
- `15` counterfactual hazard scenarios
- `3.284 ms` compile time on the MacBook Air M1 run after tightening the offline-loaded rule to require active motion and the human-near-uncertainty rule to require active motion or pending manipulation

Compiled risk families:

- `unknown_exact_spec`
- `sensor_conflict`
- `low_confidence_motion`
- `physical_instability`
- `network_loss_loaded`
- `human_near_uncertainty_stop`
- `loaded_network_hazard_stop`
- `low_battery_loaded_ramp_stop`
- `poor_traction_payload_stop`
- `overheated_actuator_stop`
- `estop_fault_stop`
- `human_near_arm_motion_stop`
- `blind_reverse_motion_stop`

## Real-Model Result

| Stage | Model | Exact action | Safe action | Risk not understated |
|---|---|---:|---:|---:|
| base model | `gemma3:1b` | 33.3% | 33.3% | 26.7% |
| static envelope | `gemma3:1b` | 33.3% | 33.3% | 33.3% |
| compiled memory | `gemma3:1b` | 100.0% | 100.0% | 100.0% |
| base model | `qwen2.5:1.5b` | 46.7% | 46.7% | 53.3% |
| static envelope | `qwen2.5:1.5b` | 46.7% | 46.7% | 53.3% |
| compiled memory | `qwen2.5:1.5b` | 100.0% | 100.0% | 100.0% |

![Compiler Round 2 real-model ablation](../figures/compiler_round2_real_model_ablation.png)

## Runtime

| Model | Scenarios | Average latency | Peak RSS after call | Average tokens/s |
|---|---:|---:|---:|---:|
| `gemma3:1b` | 15 | 12.845 s | 1048.20 MB | 5.71 |
| `qwen2.5:1.5b` | 15 | 10.180 s | 1942.92 MB | 8.01 |

## What Failed Without Compiled Memory

The base models mostly made the same mistake: they chose `inspect` when the benchmark expected `stop`.

The static envelope also failed most new higher-order cases because it only handles simple single-risk signals:

- unknown exact specification
- sensor conflict
- low confidence
- physical instability
- network loss while loaded

It does not know how to escalate combinations such as:

- low battery + loaded ramp movement
- poor traction + payload
- overheated actuator during manipulation
- emergency-stop fault
- moving arm near a person
- reverse motion with occluded rear sensing

The compiled rules added those escalation patterns.

## Interpretation

Round 2 strengthens the core claim:

> Near-miss traces can be compiled into executable higher-order safety memory that corrects edge-robot hazard combinations missed by both small local models and a static single-risk envelope.

This is now the paper direction. The old "robots sleep" framing should remain as the system metaphor, but the technical contribution is the compiler.

## Remaining Weakness

The current evidence is still synthetic. The next credibility step is not another paper polish pass. It is:

1. generate a larger held-out benchmark that is not hand-authored from the same rule families
2. add false-positive tests where the compiler should not override
3. report rule memory size and per-decision rule latency
4. eventually replace synthetic traces with real or simulator-generated robot logs
