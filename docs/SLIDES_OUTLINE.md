# 5-Slide Panel Walkthrough Outline (Optional Supporting Deck)

> Designed to fit the case study's **5-slide maximum** while foregrounding architectural thinking, trade-offs, and a live POC demo.

---

### Slide 1 — Vision & End-to-End Closed-Loop Architecture (Challenge 1)
- **Visual:** `C1-end-to-end-workflow.mmd`
- **Core Message:** Shift architecture governance left into engineering's existing workflow (Git + CI/CD + Issue Tracker)—no separate approval portal required.
- **Key Talking Point:** All 6 challenges form one closed loop: Rules-as-Code → Automated Tollgate → Version-Pinned Evidence & Specialist HITL → Advisory AI & Drift → Transition Paths.

### Slide 2 — Governance-as-Code & 4-State Deterministic Tollgate (Challenges 2 & 3)
- **Visual:** `C2-governance-as-code-model.mmd` + `C3-tollgate-state-machine.mmd`
- **Core Message:** Pair human-readable ADRs with versioned, machine-readable rules evaluated deterministically into `PASS`, `FAIL`, `EXCEPTION`, and `INSUFFICIENT_INFO`.
- **Key Trade-offs to Highlight:**
  - Why **deterministic first** (auditability, zero hallucinated passes) instead of pure LLM scoring.
  - Why **`INSUFFICIENT_INFO` ≠ `FAIL`** (routes missing data back to engineers for clarification instead of flooding security escalation queues).

### Slide 3 — Traceable Evidence & The Automation-vs-Human Boundary (Challenge 4)
- **Visual:** `C4-evidence-and-human-boundary.mmd` + Automation-vs-Human Boundary Table
- **Core Message:** Every run pins exact input SHA-256, rule pack version/SHA, Git commit, verdicts, and waiver approvals—while explicitly naming where automation stops.
- **Key Talking Point:** Automation enforces verifiable facts (encryption, runtime, retention); specialists own judgment (threat modeling, novel trade-offs, legal interpretation, compensating-control adequacy).

### Slide 4 — AI Intelligence & Architecture Transition Paths (Challenges 5 & 6)
- **Visual:** `C5-ai-governance-pipeline.mmd` + `C6-transition-paths.mmd`
- **Core Message:**
  - **AI (C5):** Advisory Design-Doc Extractor & Semantic Reviewer governed across all 6 pillars (data quality, lineage, golden-set evals, HITL gate, monitoring, PII/injection safety) + Drift Detection as 2nd use case.
  - **Transition Paths (C6):** Graph-based Current → Intermediate (Strangler/Dual-Write) → Target migration with explicit data-quality tags (`CMDB-Verified` vs. `Inferred`), sequencing trade-offs, and human gates.

### Slide 5 — Live POC Demo, Validation & Path to Production
- **Live Demo (2–3 min):**
  1. Show 5 versioned YAML rules + 2 ADRs (`rules/`, `docs/adrs/`).
  2. Run `python3 engine/evaluator.py` across the 4 mock submissions (`PASS`, `FAIL`, `EXCEPTION`, `INSUFFICIENT_INFO`) + show passing test suite (`python3 -m unittest`).
  3. Inspect a generated version-pinned JSON evidence bundle (`evidence/*.evidence.json`) + manual review checklist.
- **Clear Boundary:** Implemented (C2 + C3 + C4) vs. Conceptual-Only (C1 live integrations, C5 AI pipeline, C6 transition solver) + 4-step production roadmap (OPA/Rego IaC checks, WORM evidence store, live CI/Jira hooks, shadow-mode AI rollout).
