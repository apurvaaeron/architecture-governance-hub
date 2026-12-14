# Engineering-Led Architecture & Governance: Technical Design

## 1. Executive Summary & System Cohesion

Modern regulated enterprises need architecture governance that operates at engineering delivery speed without weakening technology, data, security, risk, or regulatory controls. Rather than treating the six challenges as isolated tools, this design connects them into a **single closed-loop governance system**:

1. **Governance-as-Code (Challenge 2)** establishes the single source of truth: version-controlled ADRs paired with machine-readable rules.
2. **End-to-End Workflow (Challenge 1)** embeds those rules into the existing engineering delivery lifecycle (Git + CI/CD + Issue Tracker) so governance happens at PR time instead of via late manual review boards.
3. **Automated Tollgate Checks (Challenge 3)** evaluate structured solution manifests deterministically into four explicit outcomes (`PASS`, `FAIL`, `EXCEPTION`, `INSUFFICIENT_INFO`) with clear escalation paths.
4. **Evidence & Manual Review (Challenge 4)** captures immutable, version-pinned audit trails for every run and explicitly defines where automation stops and specialist human judgment takes over.
5. **AI & Architecture Intelligence (Challenge 5)** reduces engineering friction upstream (extracting draft manifests and semantic hints from unstructured design docs) and monitors drift downstream—always advisory, governed, and never replacing deterministic hard controls.
6. **Architecture Transition Paths (Challenge 6)** closes the strategic loop by turning current- vs. target-state gaps into sequenced, constraint-aware migration paths with explicit trade-offs and human validation gates.

> **Vendor Neutrality:** All conceptual components are defined by role (Git VCS, CI/CD Runner, Policy Engine, Issue/Approval Tracker, Immutable Evidence Store). Specific technologies (GitHub, Jira, OPA, Python) are cited only as concrete implementation choices.

---

## 2. Implemented vs. Conceptual-Only Boundary

| Challenge | Status | What Is Included |
|---|---|---|
| **1. End-to-End Workflow** | Conceptual Design | Vendor-neutral architecture, stage interfaces, HITL branching diagram (`C1-end-to-end-workflow.mmd`) |
| **2. Architecture & Governance as Code** | **Implemented POC** + Design | 7 versioned YAML rules (`SEC-001`, `SEC-002`, `TEC-001`, `RES-001`, `REG-001`, `DAT-001`, `DAT-002`), 4 JSON Schemas, `pack.yaml`, 3 ADRs |
| **3. Automated Tollgate Checks** | **Implemented POC** + Design | Deterministic Python engine (`engine/evaluator.py`), 5 synthetic submissions, automated test suite (`engine/test_evaluator.py`) |
| **4. Evidence & Manual Review** | **Implemented POC** + Design | Version-pinned JSON evidence generator (`evidence/*.evidence.json`), SHA-256 input/rule hashing, Git SHA pinning, manual review checklists + boundary matrix |
| **5. AI & Architecture Intelligence** | Conceptual Design | Full Primary Use Case design (all 6 AI governance pillars) + Second Use Case outline (`C5-ai-governance-pipeline.mmd`) |
| **6. Architecture Transition Paths** | Conceptual Design | Graph-based current→intermediate→target method, sequencing trade-offs, human validation gates (`C6-transition-paths.mmd`) |

---

## 3. Challenge-by-Challenge Technical Design

### Challenge 1: End-to-End Workflow
*Diagram:* `docs/diagrams/C1-end-to-end-workflow.mmd`

- **Approach:** Embed governance directly into existing engineering tooling rather than creating a separate governance portal. Architects author rules in a Git repository; CI/CD pulls a pinned rule-pack tag on every change PR; the deterministic engine emits a 4-state verdict; human-in-the-loop (HITL) branching (clarification, exception approval, remediation escalation) runs through the organization's issue tracker (e.g., Jira); every run writes an immutable record to the Evidence Store feeding a governance quality dashboard.
- **Required Inputs:** Versioned rule pack release tag, active exception registry, engineering PR + human-confirmed `architecture-manifest.yaml`.
- **Expected Outputs:** PR gate status (allow/pause/block), routed HITL issue/task for non-pass outcomes, immutable JSON evidence bundle, quality metrics (pass rate, recurring rule violations, expiring waivers, review SLAs).
- **Well-Architected Alignment:**
  - *Operational Excellence:* Governance and exceptions managed as code with PR review.
  - *Security:* Least-privilege CI execution; tamper-evident WORM evidence storage.
  - *Reliability:* Deterministic sub-second checks; manual fallback if AI or tracker integrations degrade.
  - *Cost & Sustainability:* Zero standing compute for CI-triggered checks; deterministic checks run before any LLM call.
- **Key Decision & Trade-off:** Using the existing issue tracker for HITL avoids building and maintaining a bespoke approval UI and keeps engineers in their daily workflow, at the cost of enforcing strict workflow state transitions and webhook reliability in the tracker.
- **Assumptions & Limitations:** Assumes teams adopt a standardized manifest file per service/change; assumes CI branch-protection rules cannot be bypassed without break-glass audit logging.

---

### Challenge 2: Architecture & Governance as Code
*Diagram:* `docs/diagrams/C2-governance-as-code-model.mmd`

- **Approach:** Pair every human-readable ADR (`.md` + `.mmd`) with one or more **version-controlled, machine-readable rules** (`.yaml`) bundled under a semantically versioned `pack.yaml`. Draft 2020-12 JSON Schemas validate the pack, rules, manifests, and exceptions before their YAML is used. Each rule explicitly encodes `id`, `version`, `domain`, `severity`, `adr_ref`, `scope` (`change_types`, `tiers`, conditional predicates like `data.handles_pii == true`), `rationale`, `required_inputs`, deterministic `checks`, `expected_outcomes` (for all 4 states), `escalation` routing, and `manual_review_triggers`. Dedicated `DAT-001` and `DAT-002` rules govern data classification and lineage.
- **Required Inputs:** Regulatory mandates, enterprise security/data/resilience policies, approved ADRs, CODEOWNERS review approvals.
- **Expected Outputs:** Immutable, JSON-Schema-validated, semantically versioned rule pack consumable by CI/CD and engineering tooling.
- **Data Governance Rules:** `DAT-001` requires classification, an accountable data owner, and confidential/restricted labels for PII; `DAT-002` requires catalogue registration and automated lineage for confidential/restricted data, with steward review for lineage completeness.
- **Key Decision & Trade-off:** Declarative YAML rules are chosen for the POC because domain architects and auditors can read and review them directly in PRs without learning a specialized DSL. For complex cross-resource IaC graph policies in production, the same rule metadata contract can wrap **OPA/Rego** policies.
- **Assumptions & Limitations:** Declarative manifests rely on truthful declarations unless cross-checked against IaC/runtime state (addressed by Challenge 5's Drift Detector).

---

### Challenge 3: Automated Tollgate Checks
*Diagram:* `docs/diagrams/C3-tollgate-state-machine.mmd`

- **Approach:** Validate the manifest's structure and taxonomy against JSON Schema before applying the deterministic four-stage evaluation pipeline per rule. Invalid manifests return `INSUFFICIENT_INFO` with clarification routing and no rule results; invalid packs, rules, or waivers stop execution with exit code 3.
  1. **Scope Matching:** Skip rules whose `change_types`, `tiers`, or conditional scope predicates do not match (`NOT_APPLICABLE`, logged for transparency).
  2. **Input Completeness Check:** If any path in `required_inputs` is missing, `null`, empty, or `"unknown"`, return `INSUFFICIENT_INFO` with exact missing field names.
  3. **Deterministic Condition Evaluation:** Execute typed operators (`equals`, `in`, `gte`, `lte`) against declared inputs. All passing → `PASS`; check-level `when` predicates conditionally apply checks.
  4. **Exception Verification:** On check failure, query the schema-validated Exception Registry for an entry matching `(submission_id, rule_id)` where `status == approved` and `expires_at > now`. Valid waiver → `EXCEPTION`; missing, unapproved, or expired waiver → `FAIL`.
- **Roll-Up Precedence:** `FAIL` > `INSUFFICIENT_INFO` > `EXCEPTION` > `PASS`.
- **Escalation Logic:**
  - `FAIL` → Block delivery; escalate to domain owner queue (`ARCH-SEC`, `ARCH-DATA`, `ARCH-RES`, `ARCH-GOV`) with severity-based SLA.
  - `INSUFFICIENT_INFO` → Pause delivery; route clarification task back to submitting engineer.
  - `EXCEPTION` → Permit with warning; trigger renewal alert when expiry is within 30 days.
  - `PASS` → Clear automated gate; attach any triggered manual review checklist.
- **Required Inputs:** Solution manifest (`architecture-manifest.yaml`), pinned rule pack, active exception records.
- **Expected Outputs:** Per-rule verdicts, overall roll-up verdict, missing-input list, escalation routing metadata, CLI exit code for CI enforcement.
- **Rule Coverage:** Seven rules cover encryption, PII controls, approved runtime, disaster recovery, audit retention, data classification (`DAT-001`), and data lineage (`DAT-002`).
- **Exit Codes:** `PASS`/`EXCEPTION` = 0, `FAIL` = 1, `INSUFFICIENT_INFO` = 2, and governance configuration/runtime errors = 3.
- **Key Decision & Trade-off:**
  - *Deterministic over LLM-only:* Pure LLM scoring is non-deterministic and risks hallucinated passes on regulatory controls. Deterministic evaluation guarantees reproducibility and auditability; LLMs remain advisory upstream.
  - *Separating `INSUFFICIENT_INFO` from `FAIL`:* Treating missing data as a hard security failure causes alert fatigue and misroutes clarification tasks to security teams. Separating the two keeps escalation queues high-signal.
- **Assumptions & Limitations:** Assumes exception records are stored under version control or an authoritative GRC system; time-based expiry checks depend on synchronized UTC clocks.

---

### Challenge 4: Evidence & Manual Review
*Diagram:* `docs/diagrams/C4-evidence-and-human-boundary.mmd`

- **Approach:** Emit a self-contained, version-pinned JSON evidence bundle on **every** tollgate execution (pass or fail) and explicitly attach specialist manual review checklists wherever deterministic checks are insufficient.
- **Traceable Evidence Lineage:** Each bundle pins:
  - `evidence_id` (UUID) & `evaluated_at` (UTC ISO-8601)
  - `git_commit_sha`, `rule_pack_version`, `rule_pack_sha256`
  - `submission` metadata, `manifest_sha256`, and `raw_manifest_snapshot`
  - `rule_results[]` (rule ID, version, rule SHA-256, checked inputs, failed checks, missing inputs, outcome, escalation)
  - `exceptions_applied[]` (waiver ID, approver, approval date, expiry date, compensating controls)
  - `manual_review_checklist[]` (trigger reason, required evidence artifact, specialist role)
- **Where Automation Is Insufficient (Automation-vs-Human Boundary Matrix):**

| Governance Area | What Automation Verifies | Why Automation Is Insufficient | Required Manual Evidence & Specialist |
|---|---|---|---|
| **Novel Architecture Trade-offs** | Approved runtime & tier flags | Cannot judge business latency vs. consistency or long-term modularity trade-offs | ADR + trade-off matrix; **Principal / Domain Architect** |
| **Security Threat Modeling** | Encryption & RBAC declarations | Cannot reason about novel business-logic abuse paths or trust-boundary bypasses | STRIDE threat model + pen-test scope; **Security Architect** |
| **Regulatory & Privacy Law** | PII flag & audit retention years | Cannot interpret legal basis, cross-border transfer legality, or new regulatory guidance | DPIA / Legal opinion; **DPO / Compliance Officer** |
| **Compensating Control Adequacy** | Waiver exists & is unexpired | Cannot judge whether a compensating control genuinely reduces residual risk | Risk assessment + control test; **Risk Owner + Domain Architect** |
| **Cross-Domain Blast Radius** | Declared RTO/RPO & multi-AZ | Cannot validate cascading failure modes across shared legacy platforms | Failover / chaos test report; **SRE / Platform Architect** |

- **Required Inputs:** Evaluation results, Git SHA, content hashes, exception records, rule manual-review triggers.
- **Expected Outputs:** Immutable JSON evidence bundle + actionable manual review checklist.
- **Assumptions & Limitations:** In the POC, evidence is written to local JSON files under `evidence/`; production requires WORM object storage (e.g., S3 Object Lock / Azure Immutable Blob) with cryptographic signing and RBAC.

---

### Challenge 5: AI & Architecture Intelligence
*Diagram:* `docs/diagrams/C5-ai-governance-pipeline.mmd`

#### Primary AI Capability (Full Design): AI Design-Doc-to-Manifest Extractor & Semantic Reviewer
- **Purpose:** Lower engineering friction by reading unstructured PR diffs, design docs, and draft ADRs to (1) generate a draft `architecture-manifest.yaml` with exact source citations, and (2) highlight semantic/narrative gaps against enterprise ADRs before the deterministic tollgate executes.
- **Required Inputs:** Unstructured design doc / PR description, curated RAG index of approved ADRs, target manifest schema.
- **Expected Outputs:** Draft manifest YAML with per-field source citations, advisory semantic review comments, and full lineage metadata.
- **Six Mandatory AI Governance Pillars:**
  1. **Data Quality:** Only approved, version-tagged ADRs enter the RAG index (no stale drafts or wiki pages); extracted manifest fields pass strict schema and type validation before presentation.
  2. **Lineage:** Every inference logs `model_id`, `model_version`, `prompt_template_sha256`, retrieved `adr_commit_shas[]`, `source_doc_sha256`, and the engineer's confirmation/edit event.
  3. **Evaluation:** Offline golden benchmark of synthetic design docs with ground-truth manifests and planted violations measuring field-extraction precision/recall, citation faithfulness, and false-pass rate; automated CI regression gate blocks prompt/model releases that regress beyond threshold.
  4. **Human Oversight:** Strictly advisory—engineers must review and confirm the extracted manifest before tollgate submission; architects triage semantic warnings; AI can **never** override a deterministic `FAIL`.
  5. **Monitoring:** Track field override rate (proxy for extraction accuracy), semantic-comment acceptance rate, latency, token cost, and input template drift over time.
  6. **Safe Production Use:** Pre-inference PII/secret redaction, prompt-injection sanitization on untrusted PR text, zero-data-retention model endpoints, strict JSON-schema structured outputs, and automatic fallback to manual manifest authoring if the AI service is unavailable.

#### Second Use Case (Outline): Continuous Architecture Drift Detector
- **Purpose:** Close the "declared vs. deployed" gap by periodically comparing live infrastructure state (Terraform/Kubernetes/CMDB snapshots) against approved `architecture-manifest.yaml` baselines and active rule packs.
- **Mechanism:** Deterministic config diff identifies structural drift (e.g., TLS downgraded, unapproved public ingress, uncatalogued data store); an AI summarizer correlates blast radius and affected ADRs to generate prioritized remediation tickets in the issue tracker for human triage.

---

### Challenge 6 (Bonus): Architecture Transition Paths
*Diagram:* `docs/diagrams/C6-transition-paths.mmd`

- **Approach:** Model **Current State** and **Target State** as typed architecture graphs (`nodes`: services, runtimes, data stores; `edges`: sync/async calls, direct DB reads; `attributes`: tier, EOL date, regulatory scope, data-quality confidence).
- **Step-by-Step Method:**
  1. **Gap & Dependency Identification:** Diff current vs. target graphs to surface EOL/compliance gaps (e.g., Java 11 monolith, unencrypted shared DB) and hidden couplings (e.g., 4 downstream consumers reading the shared DB directly).
  2. **Constraints & Intermediate States:** Apply freeze windows, zero-downtime SLAs, and regulatory deadlines to design safe intermediate states—e.g., *State 1:* API Facade / Strangler-Fig + CDC outbox → *State 2:* Dual-write with automated reconciliation & shadow traffic (rollback trigger: `>0.01%` mismatch) → *Target:* Decoupled Java 21 service + encrypted isolated store + legacy decommission.
  3. **Sequencing Options & Trade-offs:**

| Sequencing Strategy | Strengths | Trade-offs / Risks | Best Fit When |
|---|---|---|---|
| **Compliance-First** | Eliminates EOL & regulatory exposure earliest | Higher upfront cost; delays new business features | Hard regulatory or audit deadline |
| **Risk-First Incremental** | Lowest blast radius; validates each cutover step | Longest dual-run operational overhead | Tier-1 mission-critical payment/core systems |
| **Value-First** | Fastest business ROI on new capabilities | Defers legacy tech-debt & compliance remediation | Low-risk domains without imminent EOL deadlines |

  4. **Explicit Transparency & Human Validation:** Every graph node/edge carries a data-quality tag (`CMDB-Verified`, `Inferred`, or `Assumed`). Inferred couplings (like direct DB reads) **must** be validated by Domain Architects and SREs at Phase Gate 1 before cutover begins; Compliance/Risk validates Gate 2; Product + SRE sign off Gate 3.
- **Required Inputs:** Current-state inventory (CMDB/IaC/APM traces), target-state reference architecture, constraints (deadlines, budgets, freeze windows).
- **Expected Outputs:** Gap & dependency map, intermediate-state blueprints, ranked sequencing options with trade-offs, rollback triggers, and human gate checklist.
- **Assumptions & Limitations:** CMDB data is frequently incomplete; making data-quality confidence explicit prevents false certainty in automated path planning.

---

## 4. Key Architectural Decisions & Trade-offs Summary

| Decision | Chosen Approach | Alternative Rejected | Rationale |
|---|---|---|---|
| **Control Enforcement** | Deterministic rule engine + advisory AI | Pure LLM rule evaluation | Auditability, zero hallucinated passes, repeatable regulatory evidence |
| **Missing Data Handling** | Distinct `INSUFFICIENT_INFO` state | Treat missing fields as `FAIL` | Prevents alert fatigue and routes clarifications to engineers, not security queues |
| **HITL Interface** | Existing Issue Tracker (Jira) | Bespoke approval web app | Lower maintenance cost, higher adoption, native SLA/audit workflow |
| **Rule Representation** | Versioned YAML (+ path to OPA/Rego) | Wiki/Confluence pages | Machine-readable, PR-reviewable, diffable, cryptographically pinnable |
| **Evidence Storage** | Version-pinned JSON → WORM store | Mutable DB rows or PR comments | Tamper-evident audit lineage linking exact input + rule version + decision |

---

## 5. Production Readiness Roadmap (From POC to Enterprise)

1. **Policy Scale:** Adopt OPA/Rego alongside YAML metadata for direct IaC (Terraform/Kubernetes) scanning, eliminating self-declaration blind spots.
2. **Immutable Evidence Store:** Ship JSON evidence bundles to WORM object storage with cryptographic signatures and SIEM/GRC integration.
3. **Live CI/CD & Issue Tracker Integration:** Enforce branch protection via CI runner and automate bidirectional Jira state transitions for exceptions and escalations.
4. **AI Rollout (Phased):** Launch Challenge 5 Primary Use Case in shadow mode against historical PRs, validate against the golden benchmark, then enable human-confirmed draft extraction.
5. **CMDB & Drift Loop:** Connect Challenge 5's Drift Detector and Challenge 6's Transition Graph to live CMDB/APM discovery feeds.

---

## 6. AI Tool Usage & Validation Disclosure

- **How AI Was Used:** Devin AI was used as an engineering and architecture assistant to structure the conceptual design, generate Mermaid diagrams, scaffold the deterministic Python tollgate engine, author synthetic test fixtures, and build the self-contained visual walkthrough.
- **How Outputs Were Validated:**
  - Every design decision, trade-off, and scope boundary was reviewed and steered iteratively against the case study rubric.
  - The deterministic POC was validated via an automated test suite (`engine/test_evaluator.py`) covering all 4 outcomes (`PASS`, `FAIL`, `EXCEPTION`, `INSUFFICIENT_INFO`), expired-exception fallback, scope filtering, and SHA-256 hash determinism.
  - All generated evidence bundles and Mermaid diagrams were inspected directly to confirm accuracy and consistency with the rules and ADRs.
