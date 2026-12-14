# Local Run Guide

This guide covers what each part of the repository does, the commands to run it on Windows PowerShell and what each command demonstrates. All data is synthetic.

---

## 1. Repository map

| Path | What it is | Case-study challenge |
|---|---|---|
| `README.md` | Overview, built vs designed, limitations | All |
| `PLAN.md` | Original build plan and demo script | All |
| `LOCAL_RUN.md` | This guide | — |
| `requirements.txt` | Python dependencies (`PyYAML`, `jsonschema>=4.18`) | — |
| `docs/presentation.html` | **11-slide presentation that explains every design choice.** Start here | All |
| `docs/walkthrough.html` | Detailed interactive walkthrough: clickable C1–C6 diagrams, trade-offs, evidence viewer | All |
| `docs/TECHNICAL_DESIGN.md` | Full written design for all six challenges, trade-offs, roadmap, AI-usage disclosure | All |
| `docs/SLIDES_OUTLINE.md` | 5-slide panel outline | All |
| `docs/diagrams/C1…C6-*.mmd` | Mermaid source for the six conceptual diagrams | 1–6 |
| `docs/adrs/ADR-001…003` | Architecture decision records: the human-readable *why* behind the rules | 2 |
| `rules/pack.yaml` | Versioned rule pack (`2026.12.2`) listing the active rules | 2 |
| `rules/*.yaml` | 7 machine-readable rules: `SEC-001` encryption, `SEC-002` PII, `TEC-001` runtime, `RES-001` DR, `REG-001` audit retention, `DAT-001` data classification, `DAT-002` data lineage | 2 |
| `schemas/*.schema.json` | JSON Schemas (draft 2020-12) for rules, the rule pack, manifests and waivers | 2, 3 |
| `engine/schema_validation.py` | The only code that reads YAML. Parses each file and validates it against its schema | 2, 3 |
| `engine/evaluator.py` | Deterministic tollgate: scope → completeness → checks → waiver → verdict → evidence | 3, 4 |
| `engine/test_evaluator.py` | 12 automated tests proving the behaviour | 3, 4 |
| `examples/submissions/01…05` | 5 synthetic change manifests, one per outcome path | 3 |
| `examples/exceptions/EXC-2026-042.yaml` | An approved, time-bound waiver with compensating controls | 3, 4 |
| `evidence/*.evidence.json` | Generated, version-pinned evidence records for the 5 submissions | 4 |

**Design-only (no code):** live Jira routing (C1), the AI extractor and drift detector (C5), and the transition-path planning (C6). They are covered in the diagrams, `TECHNICAL_DESIGN.md` and the presentation.

---

## 2. One-time setup

```powershell
cd C:\work
git clone https://github.com/apurvaaeron/architecture-governance-hub.git
cd architecture-governance-hub
python --version                 # needs 3.10 or newer
pip install -r requirements.txt  # PyYAML + jsonschema 4.18+
```

If you already cloned it, run `git pull` and then `pip install -r requirements.txt`.

---

## 3. Commands and what each one demonstrates

### 3.1 Open the presentation

```powershell
start docs\presentation.html
```

**Demonstrates:** the architectural thinking. Each slide gives one idea and the reason behind it. Use the arrow keys to move between slides. No server is needed.

```powershell
start docs\walkthrough.html
```

**Demonstrates:** the detailed view. Click nodes in the C1–C6 diagrams to see their rationale, compare the trade-off tables and inspect the raw evidence JSON.

### 3.2 Run the full test suite

```powershell
python -m unittest discover -s engine -v
```

Expected result: `Ran 12 tests ... OK`.

| Test | What it proves |
|---|---|
| `test_01_pass_submission` | A compliant Tier-1 service passes all 7 rules, and specialist reviews are still listed |
| `test_02_fail_submission_with_escalations` | Violations block, and each one routes to the right queue (`ARCH-SEC`, `ARCH-DATA`, `ARCH-REG`, `ARCH-DATAGOV`) |
| `test_03_exception_submission_with_valid_waiver` | An approved, unexpired waiver turns FAIL into EXCEPTION; out-of-scope rules become NOT_APPLICABLE |
| `test_03b_expired_exception_falls_back_to_fail` | The same change after the waiver expires is FAIL, so waivers cannot become permanent |
| `test_04_insufficient_info_is_not_misclassified_as_fail` | Missing or `unknown` facts give INSUFFICIENT_INFO, not FAIL |
| `test_05_evidence_hashes_are_deterministic` | The same input gives the same hashes, and schema hashes are pinned in the evidence |
| `test_06_invalid_manifest_...` | A malformed manifest (typo key, invalid tier) goes back to the engineer and no rule runs |
| `test_07_invalid_rules_raise_...` | A broken rule (bad operator, or an id that doesn't match its filename) is rejected |
| `test_08_invalid_approved_exception_...` | An "approved" waiver without compensating controls is rejected |
| `test_09_rule_fields_exist_in_manifest_schema` | Every field a rule reads is defined in the manifest contract |
| `test_10_cli_exit_codes_...` | The CLI returns 0/1/0/2/2 for the five examples, 3 for broken rules, and works from any folder |
| `test_11_non_pii_internal_classification_passes_dat_001` | DAT-001 only enforces confidential or restricted labels when the data contains PII |

### 3.3 Run the tollgate on each sample change

Run each command, then `$LASTEXITCODE` to see the exit code. In PowerShell, `$?` shows only True or False, not the code.

```powershell
python engine\evaluator.py examples\submissions\01-pass-payments-ledger.yaml;        $LASTEXITCODE
python engine\evaluator.py examples\submissions\02-fail-unencrypted-pii.yaml;         $LASTEXITCODE
python engine\evaluator.py examples\submissions\03-exception-legacy-adapter.yaml;     $LASTEXITCODE
python engine\evaluator.py examples\submissions\04-insufficient-info-analytics.yaml;  $LASTEXITCODE
python engine\evaluator.py examples\submissions\05-schema-invalid-manifest.yaml;      $LASTEXITCODE
```

| # | Output | Exit | What it demonstrates |
|---|---|---|---|
| 01 | `[PASS] payments-ledger-service` (7 PASS) | 0 | Fully compliant change continues with no human review queue |
| 02 | `[FAIL] customer-onboarding-api` (4 FAIL: SEC-001, SEC-002, REG-001, DAT-001) | 1 | No encryption, no PII tokenization, short audit retention, and PII labelled `internal`, which is a data-governance violation |
| 03 | `[EXCEPTION] swift-settlement-adapter` | 0 | Java 11 is not approved, but waiver `EXC-2026-042` is valid, so risk is accepted and visible |
| 04 | `[INSUFFICIENT_INFO] market-risk-analytics` | 2 | Encryption in transit, RTO/RPO and lineage catalogue status are unknown, so the change goes back to the engineer and is not blocked |
| 05 | `[INSUFFICIENT_INFO] cardholder-profile-service` (0 rules run) | 2 | The schema catches the typo `encryption_at_reset` and `tier: tier_9` before any rule runs |

**Exit codes, which CI/CD uses to decide what happens next:**

| Code | Meaning | Pipeline action |
|---|---|---|
| 0 | PASS or EXCEPTION | Continue |
| 1 | FAIL | Block and escalate |
| 2 | INSUFFICIENT_INFO | Pause for clarification |
| 3 | Broken rule or waiver, or engine error | Stop. Governance configuration must be fixed |

### 3.4 Generate an evidence record

```powershell
python engine\evaluator.py examples\submissions\02-fail-unencrypted-pii.yaml --out evidence\demo.evidence.json
code evidence\demo.evidence.json
```

**Demonstrates:** traceability (Challenge 4). Look for:
- `git_commit_sha`, `rule_pack.version` and `rule_pack.sha256`: which rules applied.
- `submission.manifest_sha256` and `raw_manifest_snapshot`: exactly what was assessed.
- `schemas` and `input_validation`: which input contracts were enforced.
- `rule_results[].failed_checks`: expected vs actual for every failed check.
- `rule_results[].escalation`: owner, queue and SLA.
- `manual_review_checklist`: what automation did not cover, and which specialist must review it.

Delete `evidence\demo.evidence.json` afterwards. The committed evidence files were generated the same way.

### 3.5 Live demo: flip a verdict

1. Open `examples\submissions\01-pass-payments-ledger.yaml`.
2. Change `encryption_at_rest: AES-256-KMS` to `encryption_at_rest: NONE`.
3. Re-run it:

```powershell
python engine\evaluator.py examples\submissions\01-pass-payments-ledger.yaml; $LASTEXITCODE
```

**Demonstrates:** the verdict becomes FAIL with exit 1 and escalates to `ARCH-SEC`. The decision is deterministic and explainable.

Other changes to try:

| Edit in file 01 | Result | Shows |
|---|---|---|
| `classification: internal` (the file has `handles_pii: true`) | FAIL on DAT-001 | PII must never be under-classified |
| `catalog_registered: unknown` | INSUFFICIENT_INFO on DAT-002 | Missing lineage facts are a clarification, not a violation |
| Rename `runtime:` to `runtme:` | INSUFFICIENT_INFO, schema error | Typos are caught by the schema, not silently ignored |

Undo your edits afterwards with `git checkout examples`.

### 3.6 Show that a broken rule stops the run (exit 3)

```powershell
Copy-Item -Recurse rules $env:TEMP\badrules
(Get-Content $env:TEMP\badrules\SEC-001-encryption.yaml) -replace 'operator: equals','operator: contains' | Set-Content $env:TEMP\badrules\SEC-001-encryption.yaml
python engine\evaluator.py examples\submissions\01-pass-payments-ledger.yaml --rules $env:TEMP\badrules; $LASTEXITCODE
Remove-Item -Recurse $env:TEMP\badrules
```

Expected output: `checks.1.operator: 'contains' is not one of ['equals', 'in', 'gte', 'lte']` and exit **3**.

**Demonstrates:** a broken rule never silently passes changes, and a crash can never be mistaken for a FAIL.

### 3.7 View the conceptual diagrams

Open any `docs\diagrams\*.mmd` file in VS Code with the *Markdown Preview Mermaid Support* extension, or paste it into https://mermaid.live. The same diagrams are interactive in `docs\walkthrough.html`.

| Diagram | Shows |
|---|---|
| C1 | End-to-end flow with approve, reject and clarify branches through Jira |
| C2 | Governance-as-code model: ADR → rule → JSON Schema validation → evaluator |
| C3 | Four-outcome tollgate state machine and its precedence |
| C4 | Evidence lineage and the boundary between automation and humans |
| C5 | AI extractor safety pipeline and the drift-detection second use case |
| C6 | Current → intermediate → target transition path with human gates |

---

## 4. Suggested 5-minute demo order

1. `start docs\presentation.html`: slides 1–2 for the problem and the big picture.
2. `python -m unittest discover -s engine -v`: 12 green tests.
3. Run submissions 02 and 04 (section 3.3): FAIL vs INSUFFICIENT_INFO.
4. Run submission 05: the schema catches the typo.
5. Do the live flip in section 3.5.
6. Open the evidence JSON (section 3.4).
7. Back to the presentation for slides 8–11: AI, transition paths, scope.
