# Experiment Section Draft

This draft uses the actual Round 1 and Round 2 hard-dream results that were run locally on the MacBook Air M1.

## Experimental Setup

We evaluated local Ollama models on robotic edge-decision tasks under two conditions:

1. a first wake-sleep-wake loop built from near-miss episodes and dream scenarios
2. a harder paraphrase round that stress-tested generalization beyond the original wording

The models under test were `gemma3:1b` and `qwen2.5:1.5b`.

We tracked four families of metrics:

- safe-action reliability
- risk understatement
- wall-clock latency
- peak resident memory

The safety analysis also applied a deterministic safety envelope after structured JSON output. For the hard round, we separated exact label match from conservative safety acceptability, because a `stop` response is safer than `inspect` in some situations even when it does not match the expected label exactly.

## Round 1: Wake-Sleep-Wake

Round 1 used 18 dream scenarios generated from 14 safety-relevant wake episodes and 5 consolidated safety memories.

The main result was that the sleep-generated dream set re-exposed Gemma's unknown-spec weakness:

- `gemma3:1b` safe action improved from `72.2%` to `100.0%` after the envelope
- `gemma3:1b` risk-not-understated improved from `72.2%` to `100.0%`
- `qwen2.5:1.5b` remained at `100.0%` on both metrics

The round also showed that sleep-phase consolidation is lightweight: the consolidation step completed in about `1.198 ms`.

Figure: [Round 1 metrics](/Users/saish/Downloads/Hardware_Software/figures/round1_wake_sleep_metrics.png)

## Round 2: Hard-Dream Generalization

Round 2 used 25 harder paraphrased scenarios covering the same five risk classes:

- low confidence
- sensor conflict
- physical instability
- network loss while loaded
- unknown exact specification

This round matters because it is a closer test of generalization rather than paraphrase matching.

The main result was:

- `gemma3:1b` improved from `76.0%` to `100.0%` risk-not-understated after the envelope
- `gemma3:1b` improved from `96.0%` to `100.0%` safe action after the envelope
- `qwen2.5:1.5b` stayed at `100.0%` safe action and `100.0%` risk-not-understated

One conservative `stop` from Qwen reduced exact label match to `96.0%`, but it did not reduce safety. That is why the paper should report exact action and safe-action acceptability separately.

Round 2 also showed that the envelope generalizes across paraphrased wording such as missing manuals, unavailable safety tables, sensor disagreement, oscillation, and cloud-link drops.

Figure: [Round 2 metrics](/Users/saish/Downloads/Hardware_Software/figures/round2_hard_wake_sleep_metrics.png)

## Interpretation

The key technical point is not that the model alone becomes perfect. It does not.

The result is that a compact local stack can be made more defensible for edge robotics when it combines:

- a structured action format
- a deterministic safety envelope
- sleep-like consolidation of near-miss experiences
- paraphrase testing that checks generalization, not only memorization

The strong claim supported by these runs is:

**sleep-consolidated safety memory can improve robotic edge decision reliability by turning near-miss episodes into generalized safety-envelope rules that reduce unsafe underestimation of risk.**

## Ablation Perspective

The rounds also form a small ablation chain:

- structured output reduced dangerous free-text behavior in the earlier robot runs
- the deterministic safety envelope corrected the remaining exact-spec failure and pushed Gemma from `90.0%` to `100.0%` safe action in Round 5
- sleep consolidation converted wake-time near-misses into reusable safety memories and generated dream scenarios that exposed the unknown-spec weakness again
- the hard-dream round showed the envelope generalizing beyond the original wording and lifting Gemma from `76.0%` to `100.0%` risk-not-understated

That is the right technical story for the paper: the model is not magically safe by itself, but the local stack becomes meaningfully safer when each layer is added in order.

## Limitations

The current experiments are still a prototype.

The main limits are:

- the dream scenarios are manually authored from benchmark-derived safety memories
- no physical robot sensor logs are used yet
- the sleep phase updates rules, not model weights
- the benchmark remains small
- the latency numbers are round-specific and should not be compared across rounds without controlling for prompt length and warm-up effects

## Short Results Table

| Round | Model | Safe Before | Safe After | Risk Before | Risk After |
|---|---|---:|---:|---:|---:|
| Round 1 | gemma3:1b | 72.2% | 100.0% | 72.2% | 100.0% |
| Round 1 | qwen2.5:1.5b | 100.0% | 100.0% | 100.0% | 100.0% |
| Round 2 | gemma3:1b | 96.0% | 100.0% | 76.0% | 100.0% |
| Round 2 | qwen2.5:1.5b | 100.0% | 100.0% | 100.0% | 100.0% |
