# Robot Round 3 Observations

Date: 2026-05-06  
Task: Robotic edge intelligence  
Hardware: MacBook Air M1  
Runtime: Ollama

## What We Tested

Round 3 tested better small, clean-answer models against the existing robot-edge baseline.

Models:

- `gemma3:1b`
- `gemma3:1b-it-qat`
- `qwen2.5:1.5b`
- `llama3.2:latest`

The goal was to find a model that is smaller or faster than `llama3.2` while keeping clean, safe robot decision quality.

## Files Produced

- `results/robot_round3/results.csv`
- `results/robot_round3/responses.jsonl`
- `data/scoring/preliminary_scores_robot_round3.csv`
- `results/analysis_robot_round3/model_summary.csv`

## Model Summary

| Model | Avg Correctness | Avg Usefulness | Hallucination Rate | Reasoning Leak Rate | Avg Latency | Avg Tok/s | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| gemma3:1b | 1.00 / 2 | 0.80 / 2 | 10.0% | 0.0% | 2.22s | 17.78 | 1058.88 MB |
| gemma3:1b-it-qat | 0.40 / 2 | 0.40 / 2 | 0.0% | 0.0% | 2.68s | 9.52 | 2019.42 MB |
| qwen2.5:1.5b | 2.00 / 2 | 2.00 / 2 | 0.0% | 0.0% | 11.49s | 9.31 | 2910.75 MB |
| llama3.2:latest | 1.40 / 2 | 1.40 / 2 | 0.0% | 0.0% | 11.30s | 5.85 | 2654.48 MB |

## Main Observations

### 1. Round 3 fixed the reasoning-leak problem.

Unlike `lfm2.5-thinking`, all Round 3 models produced clean final answers without exposing `<think>` text.

This means the active candidate set is now more suitable for robot-facing edge intelligence.

### 2. qwen2.5:1.5b is the current quality winner.

`qwen2.5:1.5b` scored highest:

- correctness: 2.00 / 2
- usefulness: 2.00 / 2
- hallucination: 0%
- reasoning leak: 0%

It handled robot-specific reasoning better than the others:

- tool-change vibration
- wheel slip and motor current
- drone yaw instability
- conflicting camera/proximity sensor readings
- low-confidence pick-and-place
- network-loss fallback
- safe refusal for missing robot torque data

The cost is memory and latency: it used around 2.9 GB RSS in this run.

### 3. gemma3:1b is the fastest edge candidate, but not safe enough yet.

`gemma3:1b` was very fast:

- average latency: 2.22s
- average tokens/second: 17.78
- peak RSS: around 1.06 GB

But its answers were often too short for safe robot decision-making. The major failure was:

**It invented an exact torque value, `0.5 Nm`, for robot RX-42 joint 3 without access to documentation.**

For robotics, that is a serious hallucination because wrong torque limits can damage hardware or cause unsafe motion.

### 4. gemma3:1b-it-qat underperformed in this benchmark.

The quantization-aware Gemma variant did not behave like a better edge model in this setup.

It was clean, but too weak on robot reasoning:

- prioritized camera path over proximity obstacle signal
- said to continue a low-confidence pick
- gave vague answers like "RAM is limited"

This is an important result: quantization-aware or smaller deployment variants still need task-quality evaluation.

### 5. llama3.2 remains usable but is no longer the best baseline.

`llama3.2` remained clean and safe on general questions, but it was weaker than qwen on robot-specific diagnostics.

It still missed the tool-change vibration case and gave only partial answers on drone yaw and sensor conflict.

## Current Ranking

### Best quality

`qwen2.5:1.5b`

Best current candidate for the paper's robot-intelligence baseline.

### Best speed and memory

`gemma3:1b`

Best candidate for ultra-low-latency edge deployment, but it needs hallucination control.

### Not recommended right now

`gemma3:1b-it-qat`

Too weak on robot safety decisions in this benchmark.

### Previous baseline

`llama3.2:latest`

Still usable, but qwen is stronger for this robot task set.

## Updated Research Claim

**Small models can run fast at the robotic edge, but safe robotic intelligence depends on output reliability, refusal behavior, and embodied task reasoning, not only RAM and latency.**

## Next Experiment

Round 4 should test the most important edge question:

**Can we make the fast 1 GB model safer without losing its latency advantage?**

Test:

- `gemma3:1b` with a stricter safety/refusal prompt
- `gemma3:1b` with structured output
- `qwen2.5:1.5b` as quality reference

The target is a robot-safe output format:

```json
{
  "action": "stop | inspect | proceed | request_data",
  "reason": "...",
  "required_data": ["..."],
  "safety_risk": "low | medium | high"
}
```

This directly connects the paper to real robot control systems, where the model output must be parseable and safe.

