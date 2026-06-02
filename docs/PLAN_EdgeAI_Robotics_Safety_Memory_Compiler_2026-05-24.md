# PLAN: Edge AI + Robotics Safety Memory Compiler
**Date:** 2026-05-24  
**Author:** Saish Shinde  
**Status:** Planning Document (Build Mode)

---

## Executive Summary

**Focus Area:** Ultra-lightweight, deterministic, experience-based safety memory for small language models on edge robots.

**Goal:** Build something in Edge AI + Robotics that has a realistic chance of being adopted by others, despite severe constraints (8 GB M1 MacBook + zero budget).

**Priority Order:** Strong, copy-worthy results (2) > Potential to become part of standard stack (3) > Reusable primitive (1)

**Core Thesis:** Instead of making small models safe, we compile real near-miss and failure experiences into a tiny, auditable, deterministic rule layer that runs on top of any local SLM with near-zero overhead.

---

## Current Hard Constraints

- Hardware: MacBook Air M1 with **8 GB unified memory**
- Budget: **$0** (no paid APIs, datasets, simulators, or hardware)
- Domain: Strictly **Edge AI + Robotics**
- Compute: Everything must run comfortably on commodity low-end hardware (Raspberry Pi-class or similar)

---

## Recommended Direction

**"Safety as Compilation" for Edge Robots**

We focus on turning robot near-miss and failure experiences into a **lightweight, deterministic, updatable safety memory layer** that:
- Runs in milliseconds on edge hardware
- Is fully auditable and human-readable
- Can be updated from new experiences without retraining the model
- Works as a post-processing safety envelope around any small local language model

This direction directly addresses multiple real industry pains identified in recent 2025–2026 research:
- Need for deterministic safety around probabilistic AI
- Lack of auditability in LLM-based robot systems
- Difficulty updating safety logic on edge devices
- Resource constraints for real robot deployment

---

## Detailed A-Z Plan

### Phase 0: Lock Problem Definition & Success Criteria (1–2 weeks)

**Objective:** Narrow the problem to something achievable and measurable.

**Key Tasks:**
- Select 1–2 specific high-pain scenarios in edge robotics (e.g., offline loaded movement, sensor conflict in narrow spaces, low-confidence motion near humans).
- Define precise success criteria for "copy-worthy results" on those scenarios.
- Decide acceptable validation methods (synthetic + MuJoCo is allowed for V1).

**Deliverable:** One-page Problem Definition + Success Criteria document.

**Verification:** Can explain the target problem and what "winning" looks like in under 2 minutes.

---

### Phase 1: Data Strategy (Zero-Budget) (4–8 weeks)

This is the highest-leverage and highest-risk phase.

**Prioritized Approach:**

1. **Systematic Synthetic Trace Generation** (Primary)
   - Build a proper, controlled trace generator.
   - Target: 800–1500 high-quality traces with good coverage of thresholds, compositional risks, and strong negative cases.

2. **Deep Integration of Public Datasets**
   - Fully utilize and properly label the UCI Robot Execution Failures dataset.

3. **MuJoCo-based Realistic Trace Generation**
   - Generate dynamics-related failure cases (instability, traction loss, ramp movement, etc.).

**Deliverable:** Versioned V2 Trace Dataset (minimum 800–1000 traces) with documentation.

**Success Check:** Dataset has clear coverage of the scenarios chosen in Phase 0 + strong negative set.

---

### Phase 2: Compiler & Method Improvement (Parallel with Phase 1)

**Objective:** Significantly improve the quality and coverage of discovered/executable rules.

**Focus Areas:**
- Improve `discover_safety_rules.py` (currently the weakest component for getting real lift).
- Evolve the rule DSL if needed for better expressiveness while keeping it tiny.
- Add basic versioning and update mechanisms for rules (critical for real-world use).
- Build an extremely lightweight, clean runtime safety envelope.

**Constraints:** Everything must remain extremely lightweight (< 5–10 ms inference, tiny memory footprint).

**Deliverable:** V2 Compiler + Rule Runtime.

---

### Phase 3: Rigorous Evaluation

**Objective:** Produce credible, reproducible results on the narrow problem defined in Phase 0.

**Required Comparisons:**
- Base SLM (gemma3:1b + qwen2.5:1.5b)
- Base SLM + static guardrails
- Base SLM + V1 rules
- Base SLM + V2 rules
- Strong negative control evaluation (zero or near-zero false stops)

**Additional Measurements:**
- Latency and memory usage on 8 GB M1
- (Stretch) Same measurements on Raspberry Pi-class hardware

**Deliverable:** Clean evaluation report + fully reproducible scripts.

---

### Phase 4: Packaging for Real Adoption

Even moderate results can lead to adoption if the system is trivial to use.

**Minimum Deliverables:**
- Extremely clean, well-documented GitHub repository
- One-command reproduction on 8 GB-class hardware
- Tiny, easy-to-integrate runtime library
- Clear examples: "How to add safety memory to your existing local SLM robot code"
- Human-readable and editable rule format

**Goal:** Make it dead simple for other people in Edge AI + Robotics to try and integrate.

---

### Phase 5: Distribution & Early Validation

**Realistic Path:**
1. High-quality open-source release + paper (most achievable first step)
2. Target small research groups, student projects, and hobbyists with real robots
3. Strong documentation and examples
4. (Later) Seek collaborations with groups that have better simulators or real hardware

---

## Major Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|----------|
| Rules still show little/no improvement on hard cases | High | High | Aggressively narrow scope in Phase 0 |
| Data quality remains the bottleneck | High | High | Dedicate majority of early time to systematic data generation |
| Scope creep | Medium | Medium | Ruthless enforcement of "narrow problem first" |
| Low adoption even with decent results | Medium | Medium | Extremely high focus on packaging (Phase 4) |

---

## Recommended First 4 Weeks (Minimal Action Plan)

**Week 1**
- Complete Phase 0: Lock narrow problem + success criteria
- Write Problem Definition document

**Week 2–4**
- Major data generation sprint (target 600–800 new high-quality traces)
- Begin improving the discovery engine in parallel

**Checkpoint at End of Week 4:**
- Have a significantly better dataset than current V1
- Clear definition of the problem we are solving
- Early signal on whether improved discovery is helping

---

## Success Criteria (Overall Project)

**V1 Success (Realistic in 4–6 months):**
- A clean, well-documented system that runs on 8 GB-class hardware
- Measurable improvement (or at least clear value) on at least one narrow but real robot safety scenario
- High-quality open-source release that others can easily try

**V2 Success (Stretch):**
- Evidence that multiple people or small groups are using the system
- Clear demonstration that the approach provides value others are willing to integrate

---

## Open Questions (Need User Input)

1. How narrow are you willing to go in Phase 0? (One specific scenario vs a small family of related scenarios?)

2. What does a "copy-worthy result" actually look like to you on an 8 GB machine with zero budget?

3. How much time are you realistically willing to spend primarily on data generation before wanting to see evaluation results?

4. Are you comfortable with the first 3–4 months producing "solid infrastructure + honest results" rather than dramatic gains?

---

**Document Version:** 1.0  
**Created:** 2026-05-24  
**Next Review:** After Phase 0 completion

---

*This document will be updated as the plan evolves. All changes will be tracked.* 
