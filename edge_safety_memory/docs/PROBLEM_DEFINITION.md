# Problem Definition (Phase 0)

**Project:** Edge Safety Memory  
**Date:** 2026-05-24  
**Status:** Locked for V1 (2026-05-24)

---

## Goal

Define a **narrow, high-value, and achievable** problem in Edge AI + Robotics that we can solve with our current constraints (8 GB MacBook Air M1 + $0 budget) and that has a realistic path toward results worth copying.

---

## Current Hard Constraints

- Hardware: MacBook Air M1 (8 GB unified memory)
- Budget: $0
- Domain: Strictly Edge AI + Robotics
- Compute: Everything must run comfortably on low-end edge hardware (Raspberry Pi-class or similar)

---

## Locked Decisions (V1)

**Primary Scenario:** Offline loaded movement  
- Robot carrying significant payload while network is unavailable.  
- Focus on ramps and narrow/confined spaces.  
- Key risk types: payload_shift, tilt_risk, path_blocked, low_perception_confidence.

**Success Criteria for V1:**
- 300–400 high-quality traces (strong negative set included).
- False positive rate (unnecessary stops) ≤ 5%.
- Measurable improvement over base SLM and base SLM + static guardrails.
- Full pipeline reproducible on 8 GB M1 hardware.
- Honest, modest but real improvement is acceptable.

---

## Target Problem (Locked)

We have chosen the following narrow scenario for V1:

- Real and painful in edge robotics
- Represented well by our signal schema
- Feasible to generate meaningful synthetic + MuJoCo data for
- Narrow enough to make measurable progress on

### Candidate Scenarios

| Scenario | Description | Why it might be good |
|----------|-------------|----------------------|
| Offline loaded movement | Robot moving with heavy payload while network is down (especially on ramps or in narrow spaces) | Common, high-risk, matches our earlier work |
| Sensor conflict in narrow spaces | Camera and lidar disagree while the robot is moving in tight areas | Classic failure mode, easy to model |
| Low perception confidence near humans | Robot has low confidence while operating close to people | Safety-critical, higher-order risk |
| Low battery + payload on ramps | Battery is low while carrying load on inclined surfaces | Combines multiple risks |

**Selected scenario for V1:** Offline loaded movement (ramps + narrow/confined spaces).

**Optional secondary (only if needed later):** Sensor conflict in narrow spaces.

---

## Definition of Success (What "Winning" Looks Like)

Success criteria for V1 are now locked (see Locked Decisions section above).

---

## Validation Approach

How will we prove the results are credible?

### Acceptable for V1
- Synthetic traces + MuJoCo-generated traces
- Clear negative control evaluation
- Reproducible on 8 GB M1 (and ideally on Raspberry Pi-class hardware)

### Not Required for V1
- Real robot hardware
- Closed-loop simulation with actual robot controllers
- Large-scale real-world datasets

Validation approach accepted as part of V1 lock.

---

## Open Questions

All major open questions from v0.2 have been resolved with the locked decisions above.

Remaining practical questions:
- How much data generation effort before we run the first real evaluation?
- Are we comfortable with modest but credible results for V1? (Yes, per locked criteria)

---

## Next Steps (Phase 1)

1. Update generator to produce traces targeted at "Offline loaded movement" (ramps + narrow spaces).
2. Generate first serious dataset (300–400 traces).
3. Begin building the actual safety memory compiler logic.
4. Run first proper evaluation with negative controls.

---

**Owner:** Saish Shinde  
**Reviewers:** (to be added)

---

## Version History

- v0.3 (2026-05-24): **Locked for V1** — Scenario and success criteria finalized.
- v0.2 (2026-05-24): Added concrete scenario recommendation + specific success criteria proposals.
- v0.1 (2026-05-24): Initial draft with candidates and open questions.

**This document is now locked for V1.** Changes will only be made if major blockers are discovered during Phase 1.
