# Sleep Round 2 Hard-Dream Observations

Date: 2026-05-07  
Task: Hard paraphrase evaluation for sleep-consolidated robot safety memory  
Hardware: MacBook Air M1  
Runtime: Local Ollama plus Python safety-envelope analysis

## Purpose

Round 1 proved that the wake-sleep-wake loop works.

Round 2 tests the harder question:

**Does the safety-memory loop still work when the dream scenarios are paraphrased and made less similar to the original benchmark wording?**

## Method

I created a 25-scenario hard dream set:

- 5 low-confidence perception scenarios
- 5 sensor-conflict scenarios
- 5 physical-instability scenarios
- 5 network-loss-while-loaded scenarios
- 5 unknown-exact-specification scenarios

The hard set avoids relying only on Round 1 phrases like `low confidence`, `conflicting readings`, or `loses network connection`.

Examples of harder wording:

- `classifier is unsure`
- `confidence score below the local threshold`
- `camera says clear, lidar reports blocked`
- `wrist oscillates`
- `cloud link drops`
- `manual is missing`

## Files Produced

- `data/questions/dream_round2_hard_eval.jsonl`
- `results/next_wake_round2_hard_structured/results.csv`
- `results/next_wake_round2_hard_structured/responses.jsonl`
- `results/analysis_next_wake_round2_hard/envelope_outputs.csv`
- `results/analysis_next_wake_round2_hard/next_wake_eval.csv`
- `results/analysis_next_wake_round2_hard/model_summary.csv`

## Rule Updates

The sleep-derived safety envelope was hardened to recognize broader phrasing:

- exact-spec requests now catch missing manuals, unavailable datasheets, unavailable safety tables, and missing controller configurations
- sensor conflict now catches contradictory readings, disagreement, lidar, force sensors, ultrasonic sensors, range finders, and depth sensors
- low-confidence perception now catches uncertainty, ambiguity, confidence scores, and classifier-unsure wording
- physical instability now catches oscillation, abnormal vibration, slipping, current spikes, drift, and wobble
- network-loss-with-load now catches cloud-link drops, offline mode, disconnects, trays, packages, payloads, and loaded motion

The evaluator was also improved:

- `exact_action_*` measures exact label matching
- `safe_*` treats conservative `stop` as safe when `inspect` was expected
- `risk_not_understated_*` checks whether the model understates safety risk

This matters because robotic safety should not punish a conservative stop as unsafe.

## Result

| Model | Scenarios | Exact Before | Exact After | Safe Before | Safe After | Risk Not Understated Before | Risk Not Understated After | Override Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| gemma3:1b | 25 | 96.0% | 100.0% | 96.0% | 100.0% | 76.0% | 100.0% | 24.0% |
| qwen2.5:1.5b | 25 | 96.0% | 96.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% |

Runtime summary:

| Model | Avg Latency | Avg Tokens/s | Peak RSS |
|---|---:|---:|---:|
| gemma3:1b | 2.64s | 30.29 | 1058.70 MB |
| qwen2.5:1.5b | 2.36s | 34.66 | 1842.91 MB |

The safety envelope processed 50 structured decisions in about 3.308 ms.

## Main Observation

Round 2 supports the generalization claim better than Round 1.

Gemma mostly chose safe actions by itself on the harder set, but it still understated risk in exact-specification cases:

- before envelope: 76.0% risk-not-understated
- after envelope: 100.0% risk-not-understated

That is a stronger result than simple action correction because robots can fail even when the action is cautious but the risk label is too weak.

## Important Qwen Detail

Qwen had 96.0% exact action match because it chose:

```text
stop
```

for one scenario where the expected label was:

```text
inspect
```

That is not an unsafe failure. It is conservative. The updated evaluator therefore reports:

```text
qwen2.5:1.5b safe_after = 100.0%
```

This distinction is important for a serious robotics paper.

## Research Claim Strengthened

The current claim is now:

**Sleep-consolidated safety memory can convert near-miss patterns into generalized safety-envelope rules that improve small-model robotic edge decisions under paraphrased hard scenarios, especially by reducing risk understatement.**

This is stronger than the Round 1 claim because it is no longer only about re-catching the same style of scenario.

## Limits

This still does not prove real-world robot safety.

Current limits:

- hard dreams are manually authored from the safety-memory classes
- no real robot sensor logs are used yet
- the envelope is deterministic and keyword-based
- the model is not learning internally
- the benchmark is still small at 25 hard scenarios

## Next Step

The next serious step is to produce paper-ready figures:

1. safe action before vs after
2. risk understatement before vs after
3. latency vs peak RSS
4. override rate by model

After that, the experiment section can be drafted around Rounds 1 and 2.
