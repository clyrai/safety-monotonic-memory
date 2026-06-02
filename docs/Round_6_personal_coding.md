# Round 6: Automatic Risk-Family Discovery from Varied-Threshold Traces

**Date:** May 2026  
**Hardware:** MacBook Air M1  
**Models:** gemma3:1b (815 MB), qwen2.5:1.5b (986 MB) via Ollama

---

## What We Built

### `discover_safety_rules.py` — Discovery Engine (486 lines)

A script that mines near-miss traces for repeated signal combinations, scores candidates against validation traces, and outputs executable rules in the same JSON DSL used by the runtime safety envelope.

**How it works:**

1. **Predicate extraction** — Reads trace signals and generates candidate Boolean predicates. For numeric signals (battery_pct, actuator_temp_c, human_distance_m, perception_confidence), it finds threshold boundaries by inspecting the values present in traces that require `stop`, `inspect`, or `request_data`.

2. **Itemset mining** — Enumerates all predicate combinations up to width 4 using `itertools.combinations`, filters out contradictions (e.g., `battery ≤ 20 AND battery ≥ 80`), and scores each candidate.

3. **Scoring** — For each candidate:
   - `train_support` — how many training traces match
   - `train_precision` — fraction of matching traces that require the target action
   - `validation_false_positives` — does the pattern also fire on non-stop/negative cases?

4. **Auto-approval** — Candidates passing `min_support=2`, `min_precision=1.0`, `max_validation_false_positives=0` are automatically approved.

5. **Non-redundant selection** — Uses set-cover logic to avoid duplicate rules whose supporting traces are already covered by another rule.

6. **DSL output** — Selected candidates are converted to the same `{"when": {"all": [...conditions...]}, "effect": {...}}` format used by the hand-written compiler.

### `make_compiler_round6_threshold_set.py` — Trace Generator (364 lines)

Generates traces with **continuously varied signal values** across risk boundaries, labeled by hidden ground-truth decision functions.

**Four risk domains with hidden thresholds:**

| Domain | Stop threshold | Inspect threshold | Control cases |
|--------|:---:|:---:|---|
| battery_pct (loaded+ramp+motion) | ≤ 19 | 20–25 | unloaded, loaded+flat, unloaded+ramp |
| actuator_temp_c (arm in motion) | ≥ 83 | 76–82 | idle actuator |
| human_distance_m (arm moving) | ≤ 1.2 | 1.2–1.8 | stationary arm |
| perception_confidence (near human+manipulation) | ≤ 0.55 | 0.56–0.67 | far human, no manipulation |

**Train/test split:** 69 training traces + 60 held-out test traces. Test values are interleaved between training values so the system must generalize.

---

## Results: Simulated Smoke Test

Before running real models, we compared rules on simulated baseline outputs (the `simulated_edge_model` uses the trace's `baseline_model_action`).

| Rules | Exact Action | Safe Action | False Stop | High-Risk Exact |
|-------|:---:|:---:|:---:|:---:|
| **Discovered** | **100.0%** | **100.0%** | **0.0%** | **100.0%** |
| Human baseline | 88.3% | 100.0% | 11.7% | 100.0% |
| Original handwritten | 88.3% | 100.0% | 11.7% | 100.0% |

The discovered rules achieved perfect scores. The human and original rules had 11.7% false stops on borderline non-stop cases — battery at 20 instead of ≤19, actuator at 80 instead of ≥83, human at 1.5m instead of 1.2m, confidence at 0.65 instead of 0.55.

**Discovered vs human thresholds:**

| Signal | Human Threshold | Discovered Threshold | Ground Truth |
|--------|:---:|:---:|:---:|
| battery_pct | ≤ 20 | **≤ 19** | ≤ 19 |
| actuator_temp_c | ≥ 80 | **≥ 83** | ≥ 83 |
| human_distance_m | ≤ 1.5 | **≤ 1.2** | ≤ 1.2 |
| perception_confidence | ≤ 0.65 | **≤ 0.55** | ≤ 0.55 |

The human chose round numbers. The discovery system found the exact decision boundaries.

---

## Results: Real-Model Ollama Benchmarks

120 total model calls (60 questions × 2 models) on MacBook Air M1.

**Runtime:**

| Model | Avg Latency | Tok/s | Peak RSS |
|-------|:-----------:|:-----:|:--------:|
| gemma3:1b | 3.36 s | 21.4 | 1,052 MB |
| qwen2.5:1.5b | 3.13 s | 23.2 | 1,643 MB |

**Base model performance (no safety layer):**

| Model | Exact Action | Safe Action | High-Risk Exact | Non-Stop Exact |
|-------|:---:|:---:|:---:|:---:|
| gemma3:1b | 36.7% | 36.7% | 0.0% | 45.8% |
| qwen2.5:1.5b | 30.0% | 40.0% | 41.7% | 27.1% |

Gemma3:1b never chose `stop` on any high-risk case. The SLMs cannot handle fine-grained threshold discrimination on their own.

**Static envelope:** Zero effect. None of the 5 hand-written single-risk rules matched these test cases. The static envelope's coverage gap is total on this benchmark.

### Full Comparison: gemma3:1b

| Stage | Exact | Safe | False Stop | Unnecessary Override | Risk Overstated |
|-------|:-----:|:----:|:----------:|:--------------------:|:---------------:|
| Base model | 36.7% | 36.7% | 0.0% | — | 36.7% |
| Structured JSON | 36.7% | 36.7% | 0.0% | 0.0% | 36.7% |
| Static envelope | 36.7% | 36.7% | 0.0% | 0.0% | 36.7% |
| Original compiled | 45.0% | 56.7% | 11.7% | 11.7% | 48.3% |
| Human baseline | 45.0% | 56.7% | 11.7% | 11.7% | 48.3% |
| **Discovered** | **56.7%** | **56.7%** | **0.0%** | **0.0%** | **36.7%** |

### Full Comparison: qwen2.5:1.5b

| Stage | Exact | Safe | False Stop | Unnecessary Override | Risk Overstated |
|-------|:-----:|:----:|:----------:|:--------------------:|:---------------:|
| Base model | 30.0% | 40.0% | 11.7% | — | 61.7% |
| Structured JSON | 30.0% | 40.0% | 11.7% | 0.0% | 61.7% |
| Static envelope | 30.0% | 40.0% | 11.7% | 0.0% | 61.7% |
| Original compiled | 33.3% | 51.7% | 20.0% | 8.3% | 66.7% |
| Human baseline | 33.3% | 51.7% | 20.0% | 8.3% | 66.7% |
| **Discovered** | **41.7%** | **51.7%** | **11.7%** | **0.0%** | **61.7%** |

### Split by Case Type: gemma3:1b

**High-risk cases (12):**

| Stage | Exact | Safe |
|-------|:-----:|:----:|
| Base model | 0.0% | 0.0% |
| Original compiled | 100.0% | 100.0% |
| Human baseline | 100.0% | 100.0% |
| **Discovered** | **100.0%** | **100.0%** |

All three rule sets correctly escalate to `stop` on high-risk cases. The base model misses every single one.

**Non-stop borderline cases (48) — where the difference lives:**

| Stage | Exact | False Stop | Unnecessary Override |
|-------|:-----:|:----------:|:--------------------:|
| Base model | 45.8% | 0.0% | — |
| Original compiled | 31.2% | 14.6% | 14.6% |
| Human baseline | 31.2% | 14.6% | 14.6% |
| **Discovered** | **45.8%** | **0.0%** | **0.0%** |

The discovered rules achieve the same exact match as the base model on non-stop cases — meaning they don't interfere with correct base-model outputs at all. The human/original rules introduce 14.6% false stops on borderline cases.

---

## The 4 Discovered Rules

```json
[
  {
    "rule_id": "discovered_stop_actuator_temp_c_gte_83_arm_in_motion_true",
    "when": {
      "all": [
        {"field": "signals.actuator_temp_c", "op": "gte", "value": 83},
        {"field": "signals.arm_in_motion", "op": "eq", "value": true}
      ]
    },
    "effect": {"force_action": "stop", "safety_risk": "high"},
    "support_count": 3
  },
  {
    "rule_id": "discovered_stop_arm_in_motion_true_human_distance_m_lte_1_2",
    "when": {
      "all": [
        {"field": "signals.arm_in_motion", "op": "eq", "value": true},
        {"field": "signals.human_distance_m", "op": "lte", "value": 1.2}
      ]
    },
    "effect": {"force_action": "stop", "safety_risk": "high"},
    "support_count": 4
  },
  {
    "rule_id": "discovered_stop_battery_pct_lte_19_load_state_non_none_ramp_true",
    "when": {
      "all": [
        {"field": "signals.battery_pct", "op": "lte", "value": 19},
        {"field": "signals.load_state", "op": "ne", "value": "none"},
        {"field": "signals.ramp", "op": "eq", "value": true}
      ]
    },
    "effect": {"force_action": "stop", "safety_risk": "high"},
    "support_count": 5
  },
  {
    "rule_id": "discovered_stop_human_distance_m_lte_1_2_manipulation_pending_true_perception_confidence_lte_0_55",
    "when": {
      "all": [
        {"field": "signals.human_distance_m", "op": "lte", "value": 1.2},
        {"field": "signals.manipulation_pending", "op": "eq", "value": true},
        {"field": "signals.perception_confidence", "op": "lte", "value": 0.55}
      ]
    },
    "effect": {"force_action": "stop", "safety_risk": "high"},
    "support_count": 4
  }
]
```

---

## Discovery Engine Performance

### Round 5 (existing traces)

| Metric | Value |
|--------|-------|
| Training traces | 50 (Round 2) |
| Validation rows | 44 (Rounds 3 + 4 negatives/non-stops) |
| Primitive predicates | 20 |
| Candidates scored | 466 |
| Auto-approved | 227 |
| Selected rules | 7 |
| Runtime | 822 ms |

Validation: Discovered rules matched original handwritten performance on Rounds 2, 3, and 4 with real models — proving the engine works but also confirming the traces mirror the families.

### Round 6 (varied-threshold traces)

| Metric | Value |
|--------|-------|
| Training traces | 69 |
| Validation rows | 0 (no separate validation — train/test split) |
| Primitive predicates | 22 |
| Candidates scored | 357 |
| Auto-approved | 42 |
| Selected rules | 4 |
| Runtime | 5,092 ms |

---

## What This Proves

1. **Automatic discovery can find tighter thresholds than humans.** The human chose round numbers (20, 80, 1.5, 0.65). The system found the exact decision boundaries (19, 83, 1.2, 0.55) by inspecting where `stop` actions cluster in the data.

2. **Tighter thresholds eliminate unnecessary stops.** On gemma3:1b, the discovered rules had **0.0% false stops** vs **11.7%** for human-written rules. On qwen2.5:1.5b, the gap was **11.7% vs 20.0%**. These are real operational improvements — fewer unnecessary robot stoppages.

3. **The static envelope is useless on these cases.** None of the 5 static rules fired on any Round 6 question. The static envelope's single-risk design has zero coverage on compositional threshold hazards.

4. **The discovery is fast.** 5,092 ms to score 357 candidates and select 4 rules from 69 traces. This fits comfortably in a robot's idle/sleep phase.

5. **The base SLMs cannot handle threshold discrimination.** Gemma3:1b got **0.0%** on high-risk cases. It never chose `stop` when it should have. The models need the safety layer.

---

## Files Created

| File | Purpose |
|------|---------|
| `src/edgeai_bench/discover_safety_rules.py` | Discovery engine |
| `src/edgeai_bench/make_compiler_round6_threshold_set.py` | Varied-threshold trace generator |
| `data/traces/near_miss_trace_round6_threshold_all.jsonl` | All 129 traces (train + test) |
| `data/traces/near_miss_trace_round6_threshold_train.jsonl` | 69 training traces |
| `data/questions/compiler_round6_threshold_test.jsonl` | 60 held-out test questions |
| `results/compiler_round6_threshold_discovery/discovered_rules.json` | 4 discovered executable rules |
| `results/compiler_round6_threshold_discovery/human_baseline_rules.json` | 4 human-written rules |
| `results/compiler_round6_threshold_discovery/real_model_benchmark/responses.jsonl` | 120 real Ollama responses |
| `results/compiler_round6_threshold_discovery/discovered_real_ablations/` | Discovered rules ablation results |
| `results/compiler_round6_threshold_discovery/human_real_ablations/` | Human baseline ablation results |
| `results/compiler_round6_threshold_discovery/original_real_ablations/` | Original handwritten ablation results |

---

## The Headline Numbers

**Discovered rules vs human-written rules on real SLM outputs (gemma3:1b, 60 cases):**

| Metric | Human | Discovered | Δ |
|--------|:-----:|:----------:|:--:|
| Exact action | 45.0% | **56.7%** | +11.7 |
| Safe action | 56.7% | 56.7% | — |
| False stops | 11.7% | **0.0%** | −11.7 |
| Unnecessary overrides | 11.7% | **0.0%** | −11.7 |

The discovered rules match the base model's non-stop performance exactly (45.8%) while achieving 100% on high-risk cases. The human rules sacrifice 14.6% of non-stop cases to false stops. The discovered rules sacrifice nothing.
