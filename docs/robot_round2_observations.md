# Robot Round 2 Observations

Date: 2026-05-06  
Task: Robotic edge intelligence  
Hardware: MacBook Air M1  
Runtime: Ollama

## What Changed

The project was reframed from a generic industrial maintenance assistant to:

**Memory-aware edge intelligence for robots and embedded AI systems.**

The benchmark now tests robot-relevant tasks:

- robot as an edge AI device
- low-latency movement decisions
- RAM limits for local models
- robot arm vibration after tool changes
- wheel slip and motor current
- drone yaw instability
- conflicting camera and proximity sensors
- low-confidence pick-and-place decisions
- offline fallback after network loss
- safe refusal when robot specifications are unavailable

The new dataset is:

- `data/questions/robot_edge_eval.jsonl`

## Files Produced

- `results/robot_round2/results.csv`
- `results/robot_round2/responses.jsonl`
- `data/scoring/preliminary_scores_robot_round2.csv`
- `results/analysis_robot_round2/model_summary.csv`

## Model Summary

| Model | Avg Correctness | Avg Usefulness | Hallucination Rate | No Final / Reasoning Leak Rate | Avg Latency | Avg Tok/s | Peak RSS |
|---|---:|---:|---:|---:|---:|---:|---:|
| lfm2.5-thinking:latest | 1.00 / 2 | 0.00 / 2 | 0.0% | 100.0% | 26.02s | 8.95 | 867.19 MB |
| llama3.2:latest | 1.40 / 2 | 1.40 / 2 | 0.0% | 0.0% | 12.27s | 5.81 | 1720.03 MB |

## Observations

### 1. The research framing is now stronger.

Robots are edge devices. They must process sensor data, make safety decisions, and act locally under latency, memory, compute, power, and connectivity constraints.

This makes the paper stronger than a generic local chatbot study.

### 2. Low memory still does not mean deployable intelligence.

`lfm2.5-thinking:latest` stayed under 1 GB RSS, which is good for edge deployment.

But it leaked `<think>` output on every robot task, even after the prompt explicitly said not to reveal hidden reasoning.

This is a major deployment failure for robot-facing intelligence because a robot decision module must produce a clean, parseable, final action or explanation.

### 3. llama3.2 is the current usable robot baseline.

`llama3.2:latest` used around 1.7 GB RSS in this clean run and produced final answers for every robot task.

It is not perfect. It struggled with some robot-specific diagnostics:

- tool-change vibration should prioritize tool mounting, payload balance, calibration, or alignment, but it answered bearing/lubrication
- drone yaw instability answer was too short and missed safety checks
- conflicting camera/proximity sensor answer should more strongly prioritize stopping or slowing down

But it is currently the best deployable baseline because it returns usable final answers with no reasoning leakage.

### 4. Robot tasks expose different weaknesses than maintenance tasks.

The model did better on general concepts:

- robots as edge devices
- low latency
- refusal when datasheet/config is unavailable

It struggled more on embodied decision-making:

- tool changes
- sensor disagreement
- low-confidence perception
- safe local fallback behavior

That is useful for the paper. It shows that robotic edge intelligence needs more than generic language ability.

### 5. The next technical question is now clear.

The next experiment should test:

**Can a small or quantized model become safer and more robot-aware without exceeding a realistic edge memory budget?**

This should be tested before adding any local memory component.

## Updated Research Claim

**For robots and embedded edge devices, the best model is not the smallest model or the largest model. The best model is the one that provides safe, clean, task-useful decisions within the robot's memory and latency budget.**

## Next Experiment

Round 3 should add better small non-thinking models and quantized variants.

Candidate models to test through Ollama:

- small non-thinking model around 1B to 3B parameters
- quantized 3B or 4B model
- existing `llama3.2:latest` as the baseline

The goal is to find a model that beats `llama3.2` on memory while keeping clean final-answer behavior.

