"""Automated validation suite for the deterministic architecture tollgate engine."""

from datetime import datetime, timezone
from pathlib import Path
import unittest

from engine.evaluator import evaluate_submission

ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "rules"
EXC_DIR = ROOT / "examples" / "exceptions"
SUB_DIR = ROOT / "examples" / "submissions"
FIXED_NOW = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)


class TollgateEvaluatorTests(unittest.TestCase):
    def test_01_pass_submission(self) -> None:
        ev = evaluate_submission(SUB_DIR / "01-pass-payments-ledger.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev["overall_verdict"], "PASS")
        self.assertEqual(ev["summary"]["PASS"], 5)
        self.assertEqual(ev["summary"]["FAIL"], 0)
        self.assertTrue(len(ev["manual_review_checklist"]) >= 1)

    def test_02_fail_submission_with_escalations(self) -> None:
        ev = evaluate_submission(SUB_DIR / "02-fail-unencrypted-pii.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev["overall_verdict"], "FAIL")
        failed = {r["rule_id"]: r for r in ev["rule_results"] if r["outcome"] == "FAIL"}
        self.assertEqual(set(failed.keys()), {"SEC-001", "SEC-002", "REG-001"})
        self.assertEqual(failed["SEC-001"]["escalation"]["queue"], "ARCH-SEC")
        self.assertEqual(failed["SEC-002"]["escalation"]["queue"], "ARCH-DATA")
        self.assertEqual(failed["REG-001"]["escalation"]["queue"], "ARCH-REG")

    def test_03_exception_submission_with_valid_waiver(self) -> None:
        ev = evaluate_submission(SUB_DIR / "03-exception-legacy-adapter.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev["overall_verdict"], "EXCEPTION")
        self.assertEqual(len(ev["exceptions_applied"]), 1)
        self.assertEqual(ev["exceptions_applied"][0]["exception_id"], "EXC-2026-042")
        # Non-PII Tier-2 service should skip SEC-002 and RES-001
        na = {r["rule_id"] for r in ev["rule_results"] if r["outcome"] == "NOT_APPLICABLE"}
        self.assertEqual(na, {"SEC-002", "RES-001"})

    def test_03b_expired_exception_falls_back_to_fail(self) -> None:
        after_expiry = datetime(2027, 4, 15, 0, 0, 0, tzinfo=timezone.utc)
        ev = evaluate_submission(SUB_DIR / "03-exception-legacy-adapter.yaml", RULES_DIR, EXC_DIR, after_expiry)
        self.assertEqual(ev["overall_verdict"], "FAIL")
        self.assertEqual(ev["exceptions_applied"], [])

    def test_04_insufficient_info_is_not_misclassified_as_fail(self) -> None:
        ev = evaluate_submission(SUB_DIR / "04-insufficient-info-analytics.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev["overall_verdict"], "INSUFFICIENT_INFO")
        self.assertEqual(ev["summary"]["FAIL"], 0)
        by_id = {r["rule_id"]: r for r in ev["rule_results"]}
        self.assertEqual(by_id["SEC-001"]["missing_inputs"], ["security.encryption_in_transit"])
        self.assertEqual(
            by_id["RES-001"]["missing_inputs"],
            ["resilience.rto_minutes", "resilience.rpo_minutes"],
        )

    def test_05_evidence_hashes_are_deterministic(self) -> None:
        ev1 = evaluate_submission(SUB_DIR / "01-pass-payments-ledger.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        ev2 = evaluate_submission(SUB_DIR / "01-pass-payments-ledger.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev1["submission"]["manifest_sha256"], ev2["submission"]["manifest_sha256"])
        self.assertEqual(ev1["rule_pack"]["sha256"], ev2["rule_pack"]["sha256"])


if __name__ == "__main__":
    unittest.main()
