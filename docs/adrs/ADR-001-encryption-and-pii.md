# ADR-001: Encryption Standards and PII Data Controls

- **Status:** Accepted
- **Version:** 1.2.0
- **Owner:** Enterprise Security & Data Architecture
- **Executable Rules:** `rules/SEC-001-encryption.yaml`, `rules/SEC-002-pii-controls.yaml`

## Context
Financial services workloads handle regulated customer and payment data subject to strict data-protection, audit, and cyber-resilience mandates. Historically, encryption and PII masking standards were documented in static wiki pages and checked manually late in delivery, causing late-stage rework and inconsistent audit evidence.

## Decision
1. **Encryption at Rest & In Transit (`SEC-001`):** Every service across Tiers 1–3 must encrypt persisted data using enterprise-managed keys (`AES-256-KMS` or `AES-256-CMK`) and enforce `TLS-1.3` for all network transit.
2. **PII Controls (`SEC-002`):** Any service processing Personally Identifiable Information (`data.handles_pii: true`) must implement field-level PII tokenization or masking and enforce role-based access control (`RBAC`) with least privilege.

## Consequences & Trade-offs
- **Positive:** Eliminates late-stage security findings via automated deterministic checks at PR tollgates; produces repeatable, version-pinned audit evidence.
- **Trade-off:** Legacy integrations that cannot immediately upgrade to TLS 1.3 or KMS require a formal, time-bound exception (`EXC-*`) with compensating network isolation and explicit Risk Owner sign-off.
- **Manual Review Boundary:** Automated checks verify declared controls; custom key-management designs, cross-border residency legality, and STRIDE threat modeling remain mandatory manual reviews by the Security Architect and DPO.
