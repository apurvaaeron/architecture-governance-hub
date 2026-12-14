# ADR-003: Data Classification and Lineage

## Context

Data governance requires explicit ownership and classification, together with traceable data flows for sensitive information. Automated declarations can verify that these controls are configured, but cannot inspect the actual contents or establish lineage completeness.

## Decision

Every service declares a data classification, accountable data owner, and whether it handles PII. PII-bearing data must be classified confidential or restricted. Confidential and restricted data must be registered in the enterprise catalogue and captured through automated lineage. The tollgate expresses these controls as DAT-001 and DAT-002.

## Consequences

Missing declarations route back for clarification; failed checks escalate to the Chief Data Office. Tier-1 classification and critical-data lineage receive specialist review to validate the declared controls against actual data and transformations.

## Linked Rules

- `DAT-001-data-classification.yaml` — data classification and accountable ownership.
- `DAT-002-data-lineage.yaml` — catalogue registration and automated lineage capture.
