# Market Signal + Research Gap Memo

Date: 2026-05-17

## Purpose

Summarize what the current robotics / edge AI literature is moving toward, what people appear to want, and where `EdgeAI-Bench` can still claim a distinctive contribution.

## Current Signal

Recent papers point to one clear direction: **people want local, private, low-latency robot intelligence that is also safe, auditable, and testable in closed loop**.

### Representative signals

- **RoboGuard** (`Safety Guardrails for LLM-Enabled Robots`, arXiv:2503.07885) shows demand for contextual robot guardrails plus formal enforcement.
- **ASIMOV** (`Generating Robot Constitutions & Benchmarks for Semantic Safety`) shows demand for large-scale semantic safety benchmarks and editable robot constitutions.
- **LabSafety Bench** (`Benchmarking LLMs on Safety Issues in Scientific Labs`, arXiv:2410.14182) shows demand for domain-specific safety evaluation instead of generic LLM evals.
- **Local LLM benchmarking on edge devices** (`Benchmarking Local Language Models for Social Robots using Edge Devices`, arXiv:2605.03111) shows demand for privacy-preserving, resource-aware local inference.
- **Formal guarantees** work (`Safe LLM-Controlled Robots with Formal Guarantees via Reachability Analysis`, arXiv:2503.03911) shows demand for stronger safety than heuristics or prompts.
- **Counterfactual closed-loop scenario generation** (`CounterScene`, arXiv:2603.21104) shows demand for causally grounded stress tests, not random perturbations.

## What People Want

The repeated demand across these works is:

1. **On-device or edge-first execution**
   - privacy
   - low latency
   - predictable runtime cost

2. **Safety that is explicit, not implicit**
   - guardrails
   - rules
   - constitutions
   - shields
   - runtime enforcement

3. **Behavior that can be audited**
   - readable rules
   - provenance
   - testable outputs
   - rollback/versioning

4. **Benchmarks that reflect real risk**
   - near-miss cases
   - harmful edge cases
   - closed-loop evaluation
   - counterfactual hazards

5. **Systems that improve from experience**
   - learn from incidents
   - update safety policy
   - reduce repeated failures

## Research Gap

Most existing work covers one layer of the stack, but not the full lifecycle:

- benchmark only
- guardrail only
- formal verification only
- edge deployment only
- counterfactual generation only

The missing piece is a **closed-loop safety memory system** that does all of the following:

- observes near-misses
- extracts a rule or constraint
- compiles it into executable safety logic
- tests it against adversarial or counterfactual cases
- deploys it on edge hardware
- updates it again after the next incident

That combination is where `EdgeAI-Bench` can still look distinctive.

## Best Positioning for `EdgeAI-Bench`

The strongest framing is not:

- "we built another benchmark"

It is:

- "we built a benchmark and runtime pipeline for **self-evolving robot safety memory** on edge systems."

More specifically:

> `EdgeAI-Bench` studies how near-miss traces can be compiled into executable safety memory for local robot decision support, with evaluation across latency, memory, safety, and updateability.

## Innovation Angle

The most ambitious version is a loop:

1. wake: local model makes a decision
2. runtime: a safety envelope blocks unsafe behavior
3. capture: the system stores near-misses and overrides
4. sleep: it compresses those events into safety memory
5. dream: it generates counterfactual danger cases
6. next wake: it uses the updated memory and re-evaluates

This is more novel than a static guardrail, because the safety layer itself evolves.

## Why This Matters

This direction matches both the research trend and the product need:

- robots need local decisions
- local decisions need safety
- safety needs to be auditable
- auditable safety needs to be updateable
- updateable safety needs a memory mechanism

That is the opening.

## Recommended Claim Language

Use cautious wording:

> To our knowledge, this is the first edge-first closed-loop safety memory framework for LLM-enabled robotics that compiles near-miss traces into executable rules and evaluates their runtime impact.

Avoid absolute claims like:

- "we solved robot safety"
- "this is fully novel in every component"

## Practical Next Step

Turn this memo into a concrete paper contribution stack:

- benchmark
- compiler / rule extractor
- runtime safety envelope
- closed-loop counterfactual evaluation
- versioned safety memory

That is the version most likely to feel like a real new category.
