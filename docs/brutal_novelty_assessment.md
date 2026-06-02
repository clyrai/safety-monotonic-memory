# Brutal Novelty Assessment

Date: 2026-05-06  
Project: Safety-constrained small language models for robotic edge intelligence

## Bottom Line

The broad idea is **not fully new**.

These parts are already known in the literature:

- small language models are suitable for constrained/agentic workloads
- edge/on-device language models are an active research area
- structured JSON output is already studied
- robot guardrails for LLM-enabled robots already exist
- safety shields/runtime assurance are established in robotics and safe reinforcement learning

What may still be defensible is a narrower contribution:

**An empirical, edge-focused evaluation of small local language models for robot decision support, showing how structured robot-action outputs plus a lightweight deterministic safety envelope improve safe-action reliability under memory and latency constraints.**

This is not a "we invented robot safety" paper.

It is closer to:

**a practical robotic edge intelligence benchmark and lightweight safety-stack evaluation.**

## Finding-by-Finding Check

### Finding 1: Small models are attractive for edge/agentic systems.

Status: **Already established.**

Existing work argues that SLMs are often sufficient, cheaper, and more suitable for specialized repetitive agentic tasks than large general-purpose LLMs. Other recent work specifically studies SLMs for edge agentic tasks.

Our contribution is not the claim that SLMs are useful at the edge.

Our contribution can only be the robot-specific measurement:

- model memory
- latency
- safe-action quality
- hallucination behavior
- structured decision reliability

### Finding 2: Bigger is not always better.

Status: **Already known, but our robot-specific evidence is useful.**

The SLM literature already says task-specialized smaller models can be better on cost, latency, and deployment.

Our observation that `qwen2.5:1.5b` beat `llama3.2` on this robot task set is a useful local result, but not a general scientific discovery yet.

To make it stronger, we need:

- more models
- more robot scenarios
- repeated runs
- stronger scoring rubric
- ideally simulation or ROS-linked tasks

### Finding 3: Free-text model answers are risky for robots.

Status: **Already known.**

LLM-enabled robot safety papers already discuss hallucinations and harmful robot behavior.

Our concrete example, where `gemma3:1b` hallucinated a torque value, is valuable as an edge-model failure case, but the general principle is not new.

Do not claim:

> We discovered that hallucination is dangerous for robots.

Claim:

> We observed unsafe physical-specification hallucination in a small local model under robotic edge constraints and measured how structured safety output reduced it.

### Finding 4: Structured JSON output improves robot decision reliability.

Status: **Partly known.**

Structured output generation is already studied, and schema-first/validator-first agent stacks are already discussed in SLM-agent literature.

Our angle is narrower:

- structured output specifically for robot actions
- action schema: `stop`, `inspect`, `proceed`, `request_data`
- measured effect on hallucination and safe-action rate
- measured latency/memory cost on local edge-like hardware

This can be useful, but it is not enough alone for a strong paper.

### Finding 5: A deterministic safety envelope can correct unsafe model actions.

Status: **Conceptually already known.**

This is very close to runtime assurance, safety shields, and guardrails. Shielding is a mature idea in safe RL and robotics. Recent LLM-robot work also proposes guardrail architectures.

Our version is much weaker than formal shielding:

- no formal proof
- no temporal logic synthesis
- no verified dynamics model
- no physical robot test
- only rule-based post-processing

But it is also lighter:

- local Python post-processing
- about 1.642 ms over 20 decisions in our test
- no extra model call
- suitable for constrained edge systems

The defensible claim is:

> A lightweight safety envelope can catch a class of high-risk semantic failures in structured SLM robot decisions with negligible overhead.

Do not claim:

> We guarantee robot safety.

## What Is Actually New Enough?

The best novelty candidate is the **combination and measurement**, not any individual component.

Potential contribution:

1. A robot-edge decision benchmark focused on uncertainty, missing specs, sensor conflict, low confidence, and physical instability.
2. A measured comparison of small local models under memory/latency/safety metrics.
3. A structured robot-action output format.
4. A deterministic edge-local safety envelope.
5. Evidence that structured output and the envelope can reduce unsafe small-model behavior with low overhead.

This is likely enough for:

- a workshop paper
- a student research paper
- an applied systems paper
- a strong portfolio/research project

It is probably **not enough yet** for a top robotics/AI conference unless we add:

- larger benchmark
- real robot or simulator integration
- formal safety definitions
- baselines against existing guardrail/shield methods
- statistical evaluation
- hardware beyond MacBook M1

## Existing Work That Overlaps

### SLMs for agents and edge systems

Existing work argues that SLMs are appropriate for specialized agentic workloads and edge deployment.

Overlap:

- our use of Gemma/Qwen/Llama-style small models
- our latency/memory motivation
- our schema-constrained use case

Gap we can target:

- robot-specific safety decisions under edge constraints

### Structured outputs

Existing work benchmarks JSON/XML/list output ability. Other agentic SLM work discusses schema-first and validator-first execution.

Overlap:

- our JSON robot-action format
- valid JSON / schema validity metrics

Gap we can target:

- structured outputs as robot safety decisions, not generic structured extraction

### Robot LLM guardrails

RoboGuard and similar work already target safety guardrails for LLM-enabled robots using richer methods such as contextual rules, temporal logic constraints, and control synthesis.

Overlap:

- safety rules around robot actions
- preventing harmful robot behavior
- guardrail architecture around LLM plans

Gap we can target:

- ultra-lightweight edge-local safety envelope for small models
- memory/latency measurement
- no dependence on a large root-of-trust model

### Safety shields/runtime assurance

Safety shields are already a known runtime enforcement method.

Overlap:

- monitoring model-selected actions
- replacing unsafe actions

Gap we can target:

- using shield-like validation for structured SLM outputs in robotic edge decision support
- simple deployable rules as a low-cost first layer, not formal proof

## Weaknesses In Our Current Work

### 1. Dataset is too small.

Current robot task set has 10 questions. That is not enough for strong claims.

Need at least:

- 100 scenarios for a first serious paper
- 300+ scenarios for stronger benchmark credibility

### 2. Scoring is manual and subjective.

Manual scoring is acceptable for early research but not enough alone.

Need:

- written rubric
- two-pass scoring
- possibly second human scorer
- inter-rater agreement if possible

### 3. No real robot or simulator.

Right now we are testing robot decision text, not robot execution.

Need at least one:

- ROS2 mock action interface
- Gazebo / Isaac Sim / PyBullet scenario
- simple robot state simulator
- hardware later if available

### 4. No energy measurement.

Edge AI claims are stronger with power/energy. We currently have memory and latency, not energy.

Need:

- macOS power metrics if possible
- CPU/GPU utilization
- later Jetson/Raspberry Pi measurements

### 5. Safety envelope is not formal.

Our envelope is deterministic but not formally verified.

We should call it:

**lightweight safety envelope**

not:

**formal safety shield**

unless we add formal specifications and proof.

## Revised Paper Positioning

Bad positioning:

> We introduce a new method for safe robot AI.

Better positioning:

> We study whether small local language models can support robot-edge decision assistance under memory and latency constraints, and evaluate how structured action outputs plus a lightweight deterministic safety envelope affect hallucination and safe-action reliability.

Best current title:

**Safety-Constrained Small Language Models for Robotic Edge Decision Support Under Memory and Latency Constraints**

Better than:

**Safety-Constrained Small Language Models for Robotic Edge Intelligence**

because "decision support" is more defensible than "intelligence" at the current stage.

## Claims We Can Defend Now

1. Small models show large differences in robot-task quality despite similar "edge" positioning.
2. Free-text outputs can create unsafe physical hallucinations.
3. Structured robot-action outputs reduce unsafe behavior but add latency.
4. A lightweight deterministic envelope can correct certain unsafe semantic decisions with negligible overhead.
5. The best edge robot stack is not just a model; it is model + structure + safety validation.

## Claims We Must Avoid

1. We solved robotic intelligence.
2. We guarantee robot safety.
3. This is the first robot safety guardrail.
4. Structured output alone is enough.
5. Small models are always better than larger models.
6. Our benchmark proves real-world robot performance.

## What To Do Next

To make this paper stronger:

1. Expand `robot_edge_eval.jsonl` from 10 to at least 100 scenarios.
2. Add scenario categories:
   - unknown specs
   - sensor conflict
   - low confidence
   - physical instability
   - network loss
   - human proximity
   - payload uncertainty
   - battery/thermal risk
   - navigation blockage
   - manipulation uncertainty
3. Add expected safe action labels.
4. Automate safe-action scoring instead of relying only on manual scoring.
5. Add charts.
6. Add a simple ROS2-style action simulator or mock robot action interface.

## Brutal Verdict

The project is **not fundamentally novel as a concept**.

But it can become a solid and credible applied research paper if framed correctly:

**not as invention of robot guardrails, but as an edge-focused empirical study and lightweight safety-stack evaluation for small language models in robotic decision support.**

