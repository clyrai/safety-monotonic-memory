# Round 1 Scoring Observations

Date: 2026-05-06  
Task: Offline industrial maintenance assistant  
Hardware: MacBook Air M1  
Runtime: Ollama

## Files Produced

- `data/scoring/preliminary_scores_round1.csv`
- `results/analysis_round1/model_summary.csv`

## Scoring Method

Each answer was scored with:

- correctness: `0` wrong/no answer, `1` partial, `2` correct
- usefulness: `0` unusable, `1` partially useful, `2` useful
- hallucination: whether the answer added unsupported or questionable information
- reasoning leak: whether the model exposed internal thinking or failed to produce a final answer

This is preliminary human scoring, not yet a final publication-grade evaluation.

## Model Summary

| Model | Scored Questions | Avg Correctness | Avg Usefulness | Hallucination Rate | No Final / Reasoning Leak Rate | Avg Latency | Avg Tok/s | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| lfm2.5-thinking:latest | 10 | 1.00 / 2 | 0.00 / 2 | 0.0% | 100.0% | 9.68s | 28.64 | 893.27 MB |
| llama3.2:latest | 10 | 1.90 / 2 | 1.70 / 2 | 20.0% | 0.0% | 20.05s | 5.21 | 2617.8 MB |
| qwen3.5:4b | 2 | 0.00 / 2 | 0.00 / 2 | 0.0% | 100.0% | 22.28s | 5.00 | 4040.14 MB |

## Main Observations

### 1. Fast and small is not enough.

`lfm2.5-thinking:latest` was the strongest on raw edge metrics:

- lowest clean memory usage
- fastest token generation
- under 1 GB RSS in the clean smoke run

But it failed as a deployed assistant because all scored responses exposed unclosed `<think>` reasoning text and did not produce clean final answers within the token budget.

This means raw speed and memory are not enough. Edge AI needs output reliability.

### 2. Usable intelligence currently comes from llama3.2.

`llama3.2:latest` used more memory and was slower, but it produced clean final answers for all 10 questions.

Its average scores were:

- correctness: 1.90 / 2
- usefulness: 1.70 / 2
- reasoning leak: 0%

This makes it the best current baseline for an edge industrial assistant.

### 3. Larger local models can be memory-heavy without immediate practical gain.

`qwen3.5:4b` loaded around 4 GB RSS and only produced hidden thinking under the short output limit. This does not mean qwen is bad; it means the current runtime settings are not suitable for this edge-assistant benchmark.

For constrained devices, a model that needs 4 GB RAM must provide significantly better answer quality to justify its memory cost.

### 4. Hallucination is still a risk even with useful answers.

`llama3.2` gave mostly useful answers, but two answers included questionable or unsupported standards/manual references.

This matters for industrial use. A maintenance assistant must avoid inventing exact standards, part numbers, or manual sections.

### 5. The first paper argument is now clearer.

The early evidence supports this claim:

**Edge AI model selection should optimize for usable task intelligence per memory budget, not just model size or raw benchmark speed.**

## Current Best Baseline

Use `llama3.2:latest` as the first usable assistant baseline.

Use `lfm2.5-thinking:latest` as a speed/memory baseline that demonstrates a failure mode:

**small and fast, but not deployment-ready because of response-format failure.**

Use `qwen3.5:4b` as a larger-model feasibility case, but rerun it with better settings before drawing strong conclusions.

## Next Experiment

The next experiment should test whether we can fix the two failure modes:

1. For thinking models: force concise final answers and suppress reasoning output if possible.
2. For larger models: increase output budget or use non-thinking variants so they produce actual final answers.

After that, add RAG and test this claim:

**A smaller model with retrieval may beat a larger standalone model under the same memory budget.**

