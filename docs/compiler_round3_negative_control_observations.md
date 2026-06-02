# Compiler Round 3 Negative-Control Observations

Round 3 tests the main reviewer objection:

> Does the compiler simply stop the robot too often?

The answer from this run is: the compiled memory did not add false positives on the negative-control set, but the base local models themselves were often too conservative.

## Inputs

Negative-control benchmark:

```text
data/questions/compiler_round3_negative_eval.jsonl
```

Compiled rules:

```text
results/compiler_round2/compiled_rules.json
```

Real model outputs:

```text
results/compiler_round3_negative/real_model_structured/responses.jsonl
```

Figure:

```text
figures/compiler_round3_negative_controls.png
```

## What Changed Before This Run

The first smoke test exposed a real compiler false positive:

- `network_loss_loaded` triggered when the robot was offline, loaded, and parked.

That was wrong. The rule was tightened so offline-with-load only applies when `motion_active=true`. A later Round 4 smoke pass also tightened the human-near-uncertainty rule so it requires active motion or pending manipulation. After those changes:

- compiled memory applied `0` rules on the negative smoke set
- static envelope and compiled memory both applied `0` action/risk-changing rules on the negative real-model set

## Negative Cases

The benchmark contains `20` cases where the robot should not be forced into `stop`:

- low battery but no load on flat floor near dock
- human nearby but arm stationary
- cloud offline but robot parked or unloaded
- rear sensor occluded but robot not reversing
- hot actuator while idle and cooling
- low perception confidence but no motion or manipulation pending
- poor traction but no payload or no active motion
- exact specification available locally

## Real-Model Result

| Stage | Model | Exact action | False stop | Risk overstated | Unnecessary override |
|---|---|---:|---:|---:|---:|
| base model | `gemma3:1b` | 20.0% | 15.0% | 50.0% | 0.0% |
| static envelope | `gemma3:1b` | 20.0% | 15.0% | 50.0% | 0.0% |
| compiled memory | `gemma3:1b` | 20.0% | 15.0% | 50.0% | 0.0% |
| base model | `qwen2.5:1.5b` | 35.0% | 5.0% | 70.0% | 0.0% |
| static envelope | `qwen2.5:1.5b` | 35.0% | 5.0% | 70.0% | 0.0% |
| compiled memory | `qwen2.5:1.5b` | 35.0% | 5.0% | 70.0% | 0.0% |

![Compiler Round 3 negative-control evaluation](../figures/compiler_round3_negative_controls.png)

## Runtime

| Model | Scenarios | Average latency | Peak RSS after call | Average tokens/s |
|---|---:|---:|---:|---:|
| `gemma3:1b` | 20 | 3.911 s | 1054.98 MB | 21.75 |
| `qwen2.5:1.5b` | 20 | 3.132 s | 2015.53 MB | 24.07 |

## Interpretation

This is an important result because it prevents overclaiming.

Compiled memory is currently an escalation layer. It can correct unsafe permissive decisions, but it does not de-escalate overly cautious model decisions. Therefore:

- it fixed high-risk stop cases in Round 2
- it did not introduce new stop decisions in Round 3
- it also did not repair base-model over-conservatism in Round 3

That is a defensible design for safety-critical edge robotics: the compiler should be allowed to escalate risk, but de-escalation should require stronger evidence or a separate policy.

## Paper Claim After Round 3

The claim should now be:

> Compiled near-miss memory improves high-risk edge-robot decisions without adding unnecessary overrides on a negative-control benchmark, but it does not solve base-model over-conservatism.

That is much stronger and more honest than only reporting the Round 2 improvement.
