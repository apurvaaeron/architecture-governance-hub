# Architecture & Governance Hub — Case Study

Engineering-led, automated, and evidence-based architecture governance across all six case study challenges, combining a **vendor-neutral conceptual design + 6 architecture diagrams** with a **lean, testable Proof of Concept** for Challenges 2, 3, and 4.

## What Is Implemented vs. Conceptual-Only

| Challenge | Status | Artifacts |
|---|---|---|
| **1. End-to-End Workflow** | Conceptual Design | `docs/TECHNICAL_DESIGN.md`, `docs/diagrams/C1-end-to-end-workflow.mmd` |
| **2. Architecture & Governance as Code** | **Implemented POC** + Design | `rules/pack.yaml`, 7 YAML rules (`rules/*.yaml`), 3 ADRs (`docs/adrs/`), JSON Schemas (`schemas/`), `C2-governance-as-code-model.mmd` |
| **3. Automated Tollgate Checks** | **Implemented POC** + Design | `engine/evaluator.py`, `engine/test_evaluator.py`, 5 synthetic submissions (`examples/submissions/`), 1 waiver (`examples/exceptions/`), `C3-tollgate-state-machine.mmd` |
| **4. Evidence & Manual Review** | **Implemented POC** + Design | `evidence/*.evidence.json`, manual review checklists, Automation-vs-Human Boundary Matrix, `C4-evidence-and-human-boundary.mmd` |
| **5. AI & Architecture Intelligence** | Conceptual Design | Primary AI capability (6 governance pillars) + Drift Detection 2nd use case, `C5-ai-governance-pipeline.mmd` |
| **6. Architecture Transition Paths** | Conceptual Design | Graph-based current→intermediate→target method, sequencing trade-offs, human gates, `C6-transition-paths.mmd` |

## Quick Start (Run & Validate the POC)

Requires **Python 3.10+**.

```bash
# 1. Install dependencies
python3 -m pip install -r requirements.txt

# 2. Run automated validation suite
python3 -m unittest discover -s engine -v

# 3. Run the tollgate CLI against representative submissions
python3 engine/evaluator.py examples/submissions/01-pass-payments-ledger.yaml
python3 engine/evaluator.py examples/submissions/02-fail-unencrypted-pii.yaml
python3 engine/evaluator.py examples/submissions/03-exception-legacy-adapter.yaml
python3 engine/evaluator.py examples/submissions/04-insufficient-info-analytics.yaml
python3 engine/evaluator.py examples/submissions/05-schema-invalid-manifest.yaml

# 4. Emit a version-pinned JSON evidence bundle
python3 engine/evaluator.py examples/submissions/03-exception-legacy-adapter.yaml \
  --out evidence/03-exception-legacy-adapter.evidence.json
```

### CLI Exit Codes

| Code | Meaning |
|---:|---|
| 0 | `PASS` or `EXCEPTION` |
| 1 | `FAIL` |
| 2 | `INSUFFICIENT_INFO` |
| 3 | Governance configuration or runtime error |

### Schema Validation

The engine validates every manifest, rule pack, rule, and exception against JSON Schema before using its YAML data. Structural manifest errors route back to the submitting engineer as `INSUFFICIENT_INFO` without evaluating rules. Broken rules, packs, waivers, or runtime failures stop the run with exit code 3. Missing facts remain rule-level `INSUFFICIENT_INFO`, not schema errors. The seven-rule pack includes dedicated data classification (`DAT-001`) and lineage (`DAT-002`) controls.

## Key Deliverables to Review

- **Local run guide:** `LOCAL_RUN.md` (every folder, every command, what each demonstrates)
- **Presentation (11 slides, explains every design choice):** `docs/presentation.html` (open in any browser; arrow keys to navigate)
- **Visual Walkthrough (Interactive):** `docs/walkthrough.html` (standalone HTML—open in any browser, no server needed)
- **Full Technical Design (All 6 Challenges + Trade-offs + AI Disclosure):** `docs/TECHNICAL_DESIGN.md`
- **Optional 5-Slide Panel Outline:** `docs/SLIDES_OUTLINE.md`
- **Mermaid Source Diagrams (`C1`–`C6`):** `docs/diagrams/`
- **Representative Evidence Outputs:** `evidence/*.evidence.json`

## Key Limitations & Path to Production

- **Self-declared manifests:** POC evaluates declared YAML manifests; production pairs this with OPA/Rego scanning of Terraform/Kubernetes IaC and Challenge 5's Drift Detector.
- **Local evidence files:** POC writes JSON locally; production writes signed bundles to WORM object storage (S3 Object Lock / Immutable Blob).
- **Simulated HITL & AI:** CI/CD branch protection, Jira waiver workflows, and the Challenge 5 AI extractor are designed conceptually and planned for phased rollout (shadow-mode AI first).
