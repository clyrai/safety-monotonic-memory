# First Benchmark Notes

Date: 2026-05-06  
Machine: MacBook Air M1  
Runtime: Ollama local inference

## What We Tested

We created the first benchmark for the research direction:

**Memory-aware Edge AI evaluation for small language models.**

The benchmark uses an offline industrial maintenance assistant task. Each model answers the same maintenance questions while the script records:

- wall-clock latency
- tokens per second
- model size from Ollama
- Ollama RSS memory before and after each prompt
- raw model answer

## Generated Results

Files:

- `results/smoke_ollama/results.csv`
- `results/smoke_ollama/responses.jsonl`
- `results/baseline_ollama_fast/results.csv`
- `results/baseline_ollama_fast/responses.jsonl`
- `results/qwen_limited/results.csv`
- `results/qwen_limited/responses.jsonl`

## Early Numbers

### Clean lfm2.5-thinking Smoke Run

- Questions: 10
- Average latency: 9.68 seconds
- Average tokens/second: 28.64
- RSS range: 823.38 MB to 893.27 MB

This is the strongest early candidate for low-memory local inference.

### llama3.2 Baseline Run

- Questions: 10
- Average latency: 20.05 seconds
- Average tokens/second: 5.21
- RSS range: 1861.91 MB to 2617.8 MB

This model uses more memory and is slower in the current setup, but answer quality still needs to be scored before making a final judgment.

### qwen3.5:4b Limited Run

- Questions: 2
- Average latency: 22.28 seconds
- Average tokens/second: 5.0
- RSS range: 4020.64 MB to 4040.14 MB

This model is a useful feasibility check for a larger local SLM, but it is too memory-heavy for the first edge-focused baseline.

## Important Measurement Note

The `baseline_ollama_fast` run started while qwen was still loaded in Ollama, so the first few lfm memory readings are contaminated by leftover qwen memory. For clean lfm numbers, use `results/smoke_ollama/results.csv` for now.

Before publication-grade runs, unload inactive models:

```bash
ollama stop qwen3.5:4b
ollama stop llama3.2:latest
ollama stop lfm2.5-thinking:latest
```

Then rerun each model separately.

## First Research Insight

The first experiment already supports the research problem:

**The larger local model does not automatically give a better edge deployment profile. Memory load and generation speed become major constraints before answer quality is even scored.**

This means the next step is not simply choosing the largest model that runs. The next step is to score answer quality and then compare quality per MB and quality per second.

## Output Quality Issue Found

The `lfm2.5-thinking:latest` model leaked `<think>` reasoning text in its responses and sometimes did not reach a clean final answer before the token limit. This is important for the paper because an edge assistant must provide concise user-facing answers, not hidden reasoning traces.

This creates another evaluation dimension:

- answer correctness
- answer usefulness
- hallucination
- reasoning leakage
- response format reliability

## Next Step

Create an answer-scoring file with these fields:

- `question_id`
- `model`
- `reasoning_leak`
- `correctness_score`
- `hallucination`
- `usefulness_score`
- `notes`

Then manually score the saved answers from:

- `results/smoke_ollama/responses.jsonl`
- `results/baseline_ollama_fast/responses.jsonl`
- `results/qwen_limited/responses.jsonl`

This converts the project from a speed benchmark into a real edge-intelligence benchmark.
