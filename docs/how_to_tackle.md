# How To Tackle The Edge AI SLM Research

## Strategy

Do not start by trying to build new hardware or train a model from scratch. Start by measuring the bottleneck clearly.

The first version should answer this:

**For a fixed robot-edge task, which local model setup gives the best trade-off between memory, latency, safety, and answer quality?**

## Phase 1: Baseline Local Model Benchmark

Use the MacBook Air M1 as the first ARM edge-like testbed.

Tasks:

1. Select 3 to 5 local SLMs.
2. Ask each model the same robotic edge-intelligence questions.
3. Record latency, tokens per second, and memory usage.
4. Save answers for manual scoring.

Output:

- `results/baseline_ollama/results.csv`
- `results/baseline_ollama/responses.jsonl`

This gives the first experimental table for the paper.

## Phase 2: Answer Quality Scoring

After the baseline run, score each answer:

- `2`: correct and useful
- `1`: partially correct
- `0`: wrong, vague, or hallucinated

Also mark:

- whether the answer refused correctly when information was missing
- whether it invented unsupported details
- whether it gave actionable troubleshooting steps

## Phase 3: Optional Local Memory

Add lightweight local memory only if it fits the edge constraint. This should not become a cloud RAG project. The retrieval index must be local, small, and justified by better safety or correctness.

Compare:

- model-only answer
- lightweight local-memory answer

The key research question becomes:

**Can a small local memory index make a smaller model behave more safely without breaking the robot's memory budget?**

## Phase 4: Quantization Comparison

Use Ollama or llama.cpp model variants with different quantization levels.

Compare:

- model size
- RAM usage
- latency
- answer quality
- hallucination rate

The key research question becomes:

**How much quality is lost when memory is reduced through quantization?**

## Phase 5: Paper Results

Once results are stable, write the paper around:

- problem
- hardware constraint
- experiment setup
- model configurations
- benchmark results
- decision rules for edge deployment

## First Paper Claim To Test

**A larger quantized model with retrieval can outperform a smaller standalone model while staying within practical edge memory limits.**
