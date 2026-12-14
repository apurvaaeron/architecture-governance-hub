# ADR-002: Approved Runtimes, Resilience Tiers, and Regulatory Audit Retention

- **Status:** Accepted
- **Version:** 1.1.0
- **Owner:** Platform, Resilience & Regulatory Architecture
- **Executable Rules:** `rules/TEC-001-approved-runtime.yaml`, `rules/RES-001-dr-tier.yaml`, `rules/REG-001-audit-retention.yaml`

## Context
Running end-of-life runtimes, under-provisioned disaster recovery configurations, or incomplete audit trails creates operational, cyber, and regulatory exposure. Engineering teams need clear, machine-checkable guardrails before changes reach production.

## Decision
1. **Approved Runtime Stack (`TEC-001`):** Production services must run on supported LTS runtimes (`java-17`, `java-21`, `node-20`, `node-22`, `python-3.11`, `python-3.12`). Legacy runtimes require a time-bound waiver linked to a migration plan.
2. **Resilience & DR Tiers (`RES-001`):** Tier-1 critical services must deploy across multiple availability zones (`multi_az: true`) and meet `RTO <= 15 minutes` and `RPO <= 5 minutes`.
3. **Regulatory Audit Logging (`REG-001`):** Regulated services (`regulatory.in_scope: true`) must emit immutable audit logs with a minimum retention of **7 years** (`retention_years >= 7`).

## Consequences & Trade-offs
- **Positive:** Prevents silent tech-debt accumulation and enforces operational resilience early in the SDLC.
- **Trade-off:** Strict runtime lists can slow adoption of newer languages; introducing a new runtime requires an ADR PR reviewed by the Architecture Review Board before updating `TEC-001`.
- **Manual Review Boundary:** Automated checks validate target RTO/RPO numbers and retention settings; actual failover testing, chaos engineering results, and cross-domain blast-radius analysis require manual SRE/Platform Architect verification.
