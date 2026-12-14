# Architecture Governance Case Study — Rebalanced Plan (Thinking-First & Diagram-Driven)

## 1. Objective & Strategy

Maximize **architectural judgment, trade-offs, and conceptual clarity** across all **6 challenges**, backed by a **lean, crystal-clear working POC** (Challenges 2 + 3 + 4) that you can read line-by-line and defend effortlessly in a panel discussion.

- **~70% Architectural Thinking & Conceptual Diagrams:** 6 dedicated Mermaid architecture diagrams (one per challenge), explicit architectural decisions & trade-offs, failure modes, automation boundaries, AI safety governance, and transition-path sequencing.
- **~30% Lean Working POC:** Zero UI or enterprise-plumbing boilerplate (no multi-page Next.js app, no CI/CD YAML mocks, no Jira webhook code). Instead: 5 clean YAML rules, ~150-line deterministic evaluator + automated tests, 4 synthetic submissions (`PASS`, `FAIL`, `EXCEPTION`, `INSUFFICIENT_INFO`), and version-pinned JSON evidence outputs.
- **Presentation Layer:** All diagrams live as `.mmd` files + Markdown in the repo, plus a **self-contained HTML visual walkthrough** rendering all 6 diagrams, key trade-offs, and sample evidence in one browser tab for a crisp live presentation.

### Scope Split: Implemented vs. Conceptual-Only

| Challenge | Conceptual Design & Diagram | Lean Working POC |
|---|---|---|
| **1. End-to-End Workflow** | Vendor-neutral E2E architecture + HITL branching diagram (`C1`) | Conceptual only (illustrated via diagram) |
| **2. Architecture & Governance as Code** | Governance meta-model diagram (`C2`) + rule lifecycle & ownership | **Implemented:** 5 versioned YAML rules + 2 Markdown ADRs |
| **3. Automated Tollgate Checks** | 4-state decision & escalation state machine (`C3`) + hybrid deterministic/AI rationale | **Implemented:** ~150-line deterministic CLI engine + 4 mock submissions + automated test suite |
| **4. Evidence & Manual Review** | Evidence lineage & Automation-vs-Human boundary diagram (`C4`) + boundary matrix | **Implemented:** Version-pinned JSON evidence generator (SHA-256 hashes, Git SHA, exceptions, manual review checklist) |
| **5. AI & Architecture Intelligence** | Primary AI capability + safety/governance pipeline diagram (`C5`) + 2nd use case outline | Conceptual only (with concrete input/output contract & evaluation plan) |
| **6. Architecture Transition Paths (Bonus)** | Current → Intermediate → Target transition graph (`C6`) + sequencing trade-offs | Conceptual only (synthetic financial-services migration example) |

---

## 2. Locked-In Assumptions

1. **Regulated enterprise context:** Technology, data, security, risk, and regulatory controls are mandatory; all examples and manifests use synthetic data.
2. **Vendor-neutral design:** Conceptual architecture uses abstract roles (Git VCS, CI/CD runner, policy engine, issue/approval tracker, immutable evidence store). Specific tools (GitHub, Jira, OPA, Python/TypeScript) are cited only as implementation choices.
3. **Deterministic first, AI second:** Hard security/regulatory controls run deterministically for auditability and repeatability. AI is advisory—used to reduce friction on unstructured inputs and semantic review under human oversight.
4. **HITL through existing workflow tools:** Approvals, clarifications, rejections, and exceptions run through the existing issue tracker (e.g., Jira) rather than a bespoke approval portal.
5. **Enterprise readiness shown conceptually:** High-availability storage (WORM), RBAC, SSO, CI/CD webhooks, and CMDB integration are designed clearly in diagrams and production-roadmap sections rather than mocked in POC code.

---

## 3. Target Repository Structure (`architecture-governance-hub`)

```text
architecture-governance-hub/
├── PLAN.md                                      # This updated plan
├── README.md                                    # Concise run instructions + implemented vs. conceptual split
├── docs/
│   ├── TECHNICAL_DESIGN.md                      # Decision-driven design covering all 6 challenges + AI usage disclosure
│   ├── SLIDES_OUTLINE.md                        # Optional 5-slide panel walkthrough + key talking points
│   ├── walkthrough.html                         # Self-contained visual walkthrough rendering all 6 Mermaid diagrams
│   ├── adrs/
│   │   ├── ADR-001-encryption-and-pii.md        # Backing standard for SEC-001 & SEC-002
│   │   └── ADR-002-runtime-resilience-audit.md  # Backing standard for TEC-001, RES-001, REG-001
│   └── diagrams/
│       ├── C1-end-to-end-workflow.mmd           # Challenge 1: Vendor-neutral E2E workflow & HITL branches
│       ├── C2-governance-as-code-model.mmd      # Challenge 2: Controls -> ADRs -> Versioned Rules -> Manifests
│       ├── C3-tollgate-state-machine.mmd        # Challenge 3: 4-state evaluation, precedence & escalation
│       ├── C4-evidence-and-human-boundary.mmd   # Challenge 4: Version-pinned lineage & automation-vs-human boundary
│       ├── C5-ai-governance-pipeline.mmd        # Challenge 5: AI extractor/reviewer + safety guardrails + Drift 2nd use case
│       └── C6-transition-paths.mmd              # Challenge 6: Current -> Intermediate -> Target migration graph
├── rules/
│   ├── pack.yaml                                # Rule pack version & ownership metadata
│   ├── SEC-001-encryption.yaml                  # Encryption at rest (KMS) & in transit (TLS 1.3)
│   ├── SEC-002-pii-controls.yaml                # PII tokenization/masking & RBAC (scoped to PII services)
│   ├── TEC-001-approved-runtime.yaml            # Approved runtime versions (Java 17/21, Node 20+, Python 3.11+)
│   ├── RES-001-dr-tier.yaml                     # Tier-1/Tier-2 RTO, RPO & multi-AZ requirements
│   └── REG-001-audit-retention.yaml             # Immutable audit logging & >= 7-year retention
├── examples/
│   ├── exceptions/
│   │   └── EXC-2026-042.yaml                    # Approved time-bound waiver for legacy adapter (TEC-001)
│   └── submissions/
│       ├── 01-pass-payments-ledger.yaml         # PASS
│       ├── 02-fail-unencrypted-pii.yaml         # FAIL (hard security/regulatory violations)
│       ├── 03-exception-legacy-adapter.yaml     # EXCEPTION (valid waiver EXC-2026-042)
│       └── 04-insufficient-info-analytics.yaml  # INSUFFICIENT_INFO (missing inputs -> clarification)
├── engine/
│   ├── evaluator.py                             # ~150-line deterministic 4-state engine + evidence generator + CLI
│   └── test_evaluator.py                        # Automated unit/integration tests (all 4 states + edge cases)
└── evidence/                                    # Generated representative JSON evidence outputs
    ├── 01-pass-payments-ledger.evidence.json
    ├── 02-fail-unencrypted-pii.evidence.json
    ├── 03-exception-legacy-adapter.evidence.json
    └── 04-insufficient-info-analytics.evidence.json
```

*(Note: Using clean, standard-library + PyYAML Python for the ~150-line engine keeps the POC dependency-light, immediately runnable anywhere, and effortless to walk through live in an interview—or we can use TypeScript if you prefer.)*

---

## 4. Conceptual Design & Architectural Thinking (All 6 Challenges)

Every challenge in `docs/TECHNICAL_DESIGN.md` will explicitly cover: **Approach, Required Inputs, Expected Outputs, Key Architectural Decisions & Trade-offs, Assumptions/Limitations, and Steps to Production**.

### Challenge 1 — End-to-End Workflow (`C1-end-to-end-workflow.mmd`)
- **Flow:** Governance Repo (ADRs + Rules) → Engineering Change PR (+ Manifest) → CI/CD Tollgate Trigger → Optional AI Pre-Check → Deterministic Evaluation → 4-Way Branching (`PASS` / `INSUFFICIENT_INFO` / `EXCEPTION` / `FAIL`) → HITL Issue Tracker (Clarification, Waiver Approval, Escalation) → Immutable Evidence Store → Governance Quality Dashboard.
- **Key Trade-off:** Using existing Git + CI/CD + Issue Tracker (Jira) instead of a standalone governance portal minimizes adoption friction and context switching, at the cost of requiring strict webhook/state-machine discipline in the issue tracker.

### Challenge 2 — Architecture & Governance as Code (`C2-governance-as-code-model.mmd`)
- **Meta-Model:** Regulatory/Enterprise Control → Human-Readable ADR (`.md`) → Versioned Machine-Readable Rule (`.yaml` with `id`, `version`, `scope`, `rationale`, `required_inputs`, `checks`, `expected_outcomes`, `escalation`, `manual_review_triggers`) → Solution Manifest (`architecture-manifest.yaml`).
- **Key Trade-off:** Declarative YAML rules are easy for architects to review in PRs and audit; for complex cross-resource IaC policies in production, this graduates to OPA/Rego while keeping the same metadata contract.

### Challenge 3 — Automated Tollgate Checks (`C3-tollgate-state-machine.mmd`)
- **4-State Evaluation Logic:**
  1. Scope filter (`NOT_APPLICABLE` if out of scope).
  2. Required-input completeness check → `INSUFFICIENT_INFO` if any required input is missing/unknown (routes to clarification, NOT hard fail).
  3. Deterministic check evaluation → `PASS` if all succeed.
  4. On violation, lookup Exception Registry (`submission_id` + `rule_id` + `approved` + `unexpired` + `compensating_controls`) → `EXCEPTION` if valid, else `FAIL`.
- **Roll-up Precedence:** `FAIL` > `INSUFFICIENT_INFO` > `EXCEPTION` > `PASS`.
- **Key Trade-off:** Separating `INSUFFICIENT_INFO` from `FAIL` prevents false-positive blocks and "alert fatigue" while preserving strictness; using deterministic evaluation instead of LLM scoring guarantees auditability and zero hallucinated passes.

### Challenge 4 — Evidence & Manual Review (`C4-evidence-and-human-boundary.mmd`)
- **Traceable Evidence Lineage:** Every run pins `evidence_id`, UTC timestamp, Git commit SHA, `rule_pack_version`, `rule_pack_sha256`, `manifest_sha256`, raw input snapshot, per-rule verdicts, applied exception metadata (`approver`, `expires_at`, `compensating_controls`), and required manual review checklist.
- **Automation-vs-Human Boundary Matrix:** Explicitly defines where automation stops and specialist review is mandatory:
  - Novel architectural trade-offs → **Domain / Principal Architect** (ADR + trade-off matrix)
  - Business-logic threat modeling → **Security Architect** (STRIDE threat model)
  - Regulatory/privacy interpretation → **DPO / Compliance** (DPIA / legal memo)
  - Adequacy of compensating controls on exceptions → **Risk Owner + Domain Architect**
  - Cross-domain blast radius / failure modes → **SRE / Platform Architect**

### Challenge 5 — AI & Architecture Intelligence (`C5-ai-governance-pipeline.mmd`)
- **Primary AI Capability (Full Design):** **AI Design-Doc-to-Manifest Extractor & Semantic Reviewer**
  - Extracts draft `architecture-manifest.yaml` fields (with exact source citations) from unstructured design docs/PRs and flags narrative gaps against RAG-indexed ADRs—strictly advisory, human-confirmed before the deterministic tollgate runs.
  - Covers all **6 mandatory AI governance pillars**:
    1. **Data Quality:** Only approved, version-tagged ADRs enter RAG; schema validation on extracted fields.
    2. **Lineage:** Pin model ID/version, prompt hash, retrieved ADR SHAs, source doc hash, and human confirmation event.
    3. **Evaluation:** Offline golden set (extraction precision/recall, citation faithfulness, false-pass rate) + CI regression gate before prompt/model updates.
    4. **Human Oversight:** Engineer confirms extracted manifest; architect reviews semantic flags; overrides logged as eval feedback.
    5. **Monitoring:** Override rate, acceptance rate, latency, cost, and drift across templates.
    6. **Safe Production Use:** Pre-inference PII/secret redaction, prompt-injection defense on untrusted PR text, zero-data-retention endpoints, strict structured output parsing, and fallback to manual manifest entry.
- **Second Use Case (Outline):** **Continuous Architecture Drift Detector** — compares deployed IaC/CMDB runtime state against approved manifests and rule packs to flag unauthorized production drift (e.g., downgraded TLS, uncatalogued data stores) with blast-radius context.

### Challenge 6 (Bonus) — Architecture Transition Paths (`C6-transition-paths.mmd`)
- **Method:** Represent Current State and Target State as typed architecture graphs (services, data stores, runtimes, couplings, regulatory tags, EOL dates).
- **Example Flow:** Legacy Monolith (Java 11 + shared DB) → Intermediate State 1 (API Facade / Strangler-Fig + CDC) → Intermediate State 2 (Dual-write + reconciliation + shadow traffic) → Target State (Decoupled Tier-1 service on Java 21 + isolated encrypted store + legacy decommission).
- **Sequencing Options & Trade-offs:** Compare **Compliance-First** (meets regulatory/EOL deadlines, higher short-term cost) vs. **Risk-First Incremental** (lowest blast radius, longer dual-run cost) vs. **Value-First** (fastest business ROI, defers tech-debt risk).
- **Explicit Transparency:** Data-quality confidence tags (`CMDB-verified` vs. `inferred` vs. `assumed`), explicit assumptions, rollback triggers, and mandatory human validation gates (Architect + SRE + Product Owner) between phases.

---

## 5. Validation Plan (POC)

Automated tests (`engine/test_evaluator.py`) verify:
1. `01-pass-payments-ledger.yaml` → `PASS`
2. `02-fail-unencrypted-pii.yaml` → `FAIL` (exact rule failures + escalation owners)
3. `03-exception-legacy-adapter.yaml` → `EXCEPTION` (valid waiver `EXC-2026-042` attached)
4. Expired exception edge case → falls back to `FAIL`
5. `04-insufficient-info-analytics.yaml` → `INSUFFICIENT_INFO` (exact missing fields listed, not `FAIL`)
6. Scope filtering → PII rule `SEC-002` returns `NOT_APPLICABLE` for non-PII service
7. Evidence determinism → identical inputs + rule pack produce identical `manifest_sha256` and `rule_pack_sha256`

---

## 6. Execution Schedule (~45 Minutes)

| Time Box | Deliverable |
|---|---|
| **0–15 min** | Write all **6 Mermaid conceptual diagrams** (`C1`–`C6`) + comprehensive, decision-driven `docs/TECHNICAL_DESIGN.md` (all 6 challenges, trade-offs, Well-Architected alignment, AI disclosure) + `docs/SLIDES_OUTLINE.md` |
| **15–30 min** | Build **lean POC**: 5 YAML rules, 2 ADRs, 4 mock submissions + 1 exception, ~150-line deterministic Python engine + automated tests; run tests and generate `evidence/*.json` |
| **30–40 min** | Build self-contained `docs/walkthrough.html` rendering all 6 Mermaid diagrams, trade-offs, and live evidence samples + concise `README.md` |
| **40–45 min** | Run full test suite, verify HTML walkthrough renders cleanly, and deliver final package |
