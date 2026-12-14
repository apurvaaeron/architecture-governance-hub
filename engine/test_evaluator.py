"""Automated validation suite for the deterministic architecture tollgate engine."""

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from engine.evaluator import evaluate_submission, load_rule_pack
from engine.schema_validation import SchemaValidationError

ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "rules"
EXC_DIR = ROOT / "examples" / "exceptions"
SUB_DIR = ROOT / "examples" / "submissions"
FIXED_NOW = datetime(2026, 12, 14, 12, 0, 0, tzinfo=timezone.utc)


class TollgateEvaluatorTests(unittest.TestCase):
    def test_01_pass_submission(self) -> None:
        ev = evaluate_submission(SUB_DIR / "01-pass-payments-ledger.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev["overall_verdict"], "PASS")
        self.assertEqual(ev["summary"]["PASS"], 7)
        self.assertEqual(ev["summary"]["FAIL"], 0)
        self.assertTrue(len(ev["manual_review_checklist"]) >= 1)

    def test_02_fail_submission_with_escalations(self) -> None:
        ev = evaluate_submission(SUB_DIR / "02-fail-unencrypted-pii.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev["overall_verdict"], "FAIL")
        failed = {r["rule_id"]: r for r in ev["rule_results"] if r["outcome"] == "FAIL"}
        self.assertEqual(set(failed.keys()), {"SEC-001", "SEC-002", "REG-001", "DAT-001"})
        self.assertEqual(failed["SEC-001"]["escalation"]["queue"], "ARCH-SEC")
        self.assertEqual(failed["SEC-002"]["escalation"]["queue"], "ARCH-DATA")
        self.assertEqual(failed["REG-001"]["escalation"]["queue"], "ARCH-REG")
        self.assertEqual(failed["DAT-001"]["escalation"]["queue"], "ARCH-DATAGOV")
        self.assertEqual(failed["DAT-001"]["failed_checks"][0]["actual"], "internal")
        by_id = {r["rule_id"]: r for r in ev["rule_results"]}
        self.assertEqual(by_id["DAT-002"]["outcome"], "NOT_APPLICABLE")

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
        self.assertEqual(by_id["DAT-002"]["missing_inputs"], ["data.lineage.catalog_registered"])

    def test_05_evidence_hashes_are_deterministic(self) -> None:
        ev1 = evaluate_submission(SUB_DIR / "01-pass-payments-ledger.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        ev2 = evaluate_submission(SUB_DIR / "01-pass-payments-ledger.yaml", RULES_DIR, EXC_DIR, FIXED_NOW)
        self.assertEqual(ev1["submission"]["manifest_sha256"], ev2["submission"]["manifest_sha256"])
        self.assertEqual(ev1["rule_pack"]["sha256"], ev2["rule_pack"]["sha256"])
        self.assertEqual(len(ev1["schemas"]), 4)
        self.assertTrue(ev1["input_validation"]["valid"])

    def test_06_invalid_manifest_is_insufficient_info_without_rule_evaluation(self) -> None:
        ev = evaluate_submission(
            SUB_DIR / "05-schema-invalid-manifest.yaml", RULES_DIR, EXC_DIR, FIXED_NOW
        )
        self.assertEqual(ev["overall_verdict"], "INSUFFICIENT_INFO")
        self.assertEqual(ev["rule_results"], [])
        errors = "\n".join(ev["input_validation"]["errors"])
        self.assertIn("encryption_at_reset", errors)
        self.assertIn("tier", errors)

    def test_07_invalid_rules_raise_schema_validation_error(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            rules_dir = Path(temp_dir) / "rules"
            shutil.copytree(RULES_DIR, rules_dir)
            rule_path = rules_dir / "SEC-001-encryption.yaml"
            original = rule_path.read_text(encoding="utf-8")
            rule_path.write_text(
                original.replace("operator: in", "operator: contains", 1),
                encoding="utf-8",
            )
            with self.assertRaises(SchemaValidationError):
                load_rule_pack(rules_dir)

            rule_path.write_text(original.replace("id: SEC-001", "id: SEC-002", 1), encoding="utf-8")
            with self.assertRaises(SchemaValidationError):
                load_rule_pack(rules_dir)

    def test_08_invalid_approved_exception_requires_controls(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            exception_path = Path(temp_dir) / "EXC-2026-042.yaml"
            exception = (EXC_DIR / "EXC-2026-042.yaml").read_text(encoding="utf-8")
            exception_path.write_text(
                exception.split("\ncompensating_controls:")[0] + "\n",
                encoding="utf-8",
            )
            with self.assertRaises(SchemaValidationError):
                evaluate_submission(
                    SUB_DIR / "01-pass-payments-ledger.yaml",
                    RULES_DIR,
                    Path(temp_dir),
                    FIXED_NOW,
                )

    def test_09_rule_fields_exist_in_manifest_schema(self) -> None:
        _, rules, _ = load_rule_pack(RULES_DIR)
        schema = json.loads((ROOT / "schemas" / "manifest.schema.json").read_text(encoding="utf-8"))
        fields = set()
        for rule, _ in rules:
            fields.update(rule["required_inputs"])
            conditions = list(rule["scope"]["conditions"])
            for check in rule["checks"]:
                fields.add(check["field"])
                conditions.extend(check.get("when", []))
            fields.update(condition["field"] for condition in conditions)

        for field in fields:
            node = schema
            for segment in field.split("."):
                self.assertIn(segment, node.get("properties", {}), field)
                node = node["properties"][segment]

    def test_10_cli_exit_codes_and_root_relative_defaults(self) -> None:
        cases = [
            ("01-pass-payments-ledger.yaml", 0),
            ("02-fail-unencrypted-pii.yaml", 1),
            ("03-exception-legacy-adapter.yaml", 0),
            ("04-insufficient-info-analytics.yaml", 2),
            ("05-schema-invalid-manifest.yaml", 2),
        ]
        evaluator = ROOT / "engine" / "evaluator.py"
        for manifest_name, expected_code in cases:
            result = subprocess.run(
                [sys.executable, str(evaluator), str(SUB_DIR / manifest_name)],
                cwd=ROOT / "engine",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, expected_code, result.stderr)

        with tempfile.TemporaryDirectory() as temp_dir:
            rules_dir = Path(temp_dir) / "rules"
            shutil.copytree(RULES_DIR, rules_dir)
            rule_path = rules_dir / "SEC-001-encryption.yaml"
            rule_path.write_text(
                rule_path.read_text(encoding="utf-8").replace(
                    "operator: in", "operator: contains", 1
                ),
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(evaluator),
                    str(SUB_DIR / "01-pass-payments-ledger.yaml"),
                    "--rules",
                    str(rules_dir),
                ],
                cwd=ROOT / "engine",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 3, result.stderr)

    def test_11_non_pii_internal_classification_passes_dat_001(self) -> None:
        source = (SUB_DIR / "01-pass-payments-ledger.yaml").read_text(encoding="utf-8")
        manifest = source.replace("classification: restricted", "classification: internal")
        manifest = manifest.replace("handles_pii: true", "handles_pii: false", 1)
        with tempfile.TemporaryDirectory() as temp_dir:
            manifest_path = Path(temp_dir) / "non-pii-internal.yaml"
            manifest_path.write_text(manifest, encoding="utf-8")
            ev = evaluate_submission(manifest_path, RULES_DIR, EXC_DIR, FIXED_NOW)
        dat001 = next(r for r in ev["rule_results"] if r["rule_id"] == "DAT-001")
        self.assertEqual(dat001["outcome"], "PASS")
        self.assertEqual(dat001["failed_checks"], [])


if __name__ == "__main__":
    unittest.main()
