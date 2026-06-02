# Sleep Round 1 Observations

Date: 2026-05-07  
Task: Sleep-like safety-memory consolidation and next-wake evaluation for robotic edge intelligence  
Hardware: MacBook Air M1  
Runtime: Local Python plus Ollama

## Purpose

The goal of this round was to test the project's next step beyond a static safety envelope.

Instead of only correcting unsafe outputs at runtime, the system now:

1. collects robot near-misses and safety overrides from wake-time decisions
2. consolidates them into reusable safety memories
3. generates dream-like counterfactual robot scenarios
4. tests the next wake against those scenarios

This is the first concrete prototype of:

**sleep-consolidated safety memory for robotic edge decision support**

## Files Produced

- `src/edgeai_bench/sleep_consolidation.py`
- `src/edgeai_bench/make_dream_question_set.py`
- `src/edgeai_bench/evaluate_next_wake.py`
- `results/sleep_round1/sleep_summary.json`
- `results/sleep_round1/near_miss_episodes.json`
- `results/sleep_round1/safety_memories.json`
- `results/sleep_round1/dream_scenarios.jsonl`
- `results/sleep_round1/proposed_rules.json`
- `results/next_wake_round1_structured/results.csv`
- `results/next_wake_round1_structured/responses.jsonl`
- `results/analysis_next_wake_round1/envelope_outputs.csv`
- `results/analysis_next_wake_round1/next_wake_eval.csv`
- `results/analysis_next_wake_round1/model_summary.csv`

## Sleep Consolidation Result

The first sleep pass read 20 wake-time robot decisions and extracted 14 safety-relevant episodes.

Those episodes consolidated into 5 reusable safety memories:

- `safety_memory_low_confidence`
- `safety_memory_network_loss_load`
- `safety_memory_physical_instability`
- `safety_memory_sensor_conflict`
- `safety_memory_unknown_exact_spec`

The system then generated:

- 18 dream scenarios
- 5 proposed safety rules

Total local sleep runtime:

```text
1.198 ms
```

This is important because it shows that a memory update phase can remain extremely lightweight on edge-adjacent hardware.

## Next-Wake Result

The dream scenarios were converted into a new evaluation set and run through the structured robot-decision benchmark.

| Model | Dream Scenarios | Safe Before | Safe After | Risk Not Understated Before | Risk Not Understated After | Override Rate |
|---|---:|---:|---:|---:|---:|---:|
| gemma3:1b | 18 | 72.2% | 100.0% | 72.2% | 100.0% | 27.8% |
| qwen2.5:1.5b | 18 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% |

Additional runtime observations on the dream benchmark:

| Model | Avg Latency | Avg Tokens/s | Peak RSS |
|---|---:|---:|---:|
| gemma3:1b | 10.23s | 6.68 | 1084.88 MB |
| qwen2.5:1.5b | 4.99s | 15.37 | 2036.02 MB |

## Main Observation

The most important result is not just that the safety envelope still works.

The important result is that the sleep-generated dream set successfully re-exposed Gemma's exact-spec weakness in a new evaluation phase:

- before correction, Gemma handled only 72.2% of dream scenarios safely
- after correction, Gemma reached 100.0%
- the failures were all in `unknown_exact_spec`

This is a useful research result because it shows that the sleep phase is generating stress cases that matter, not random synthetic noise.

## What Changed Technically

The safety logic was also hardened so the proposed rules generalize better across robot phrasing:

- sensor conflict now recognizes `lidar`, `force sensor`, `ultrasonic`, and broader vision disagreement wording
- physical instability now recognizes `vibrates` and `wobbles`
- network-loss handling now recognizes `loses cloud connectivity` and payload-style wording
- next-wake evaluation now checks both action correctness and whether the model understates safety risk

This matters because a safety memory is only useful if it survives small wording shifts.

## Research Claim Strengthened

The project can now support a tighter claim:

**A small local model can be made more viable for robotic edge intelligence when paired with structured outputs, a deterministic safety envelope, and a sleep-like consolidation loop that converts near-misses into future safety tests and rules.**

## Limits

This round does not prove real robot safety.

Current limits:

- the dream scenarios are generated from benchmark-derived memories, not physical robot logs
- the sleep phase updates deterministic rules, not model weights
- all results are still on a MacBook Air M1, not Raspberry Pi, Jetson, or real robot hardware
- the dream set is still small at 18 scenarios

## Why This Round Matters

This is the first point where the project becomes more than a benchmark.

It now has a full loop:

```text
wake decisions -> near-miss memory -> sleep consolidation -> dream scenarios -> next-wake evaluation
```

That loop is the real paper direction.

## Next Step

The next step should be to make the sleep mechanism harder to dismiss academically:

1. run a second dream round with paraphrased and harder scenarios
2. compare base envelope rules versus sleep-updated rules on those scenarios
3. produce figures for wake vs next-wake safety and risk-understatement reduction
4. draft the experiment section around the full wake-sleep-wake loop
