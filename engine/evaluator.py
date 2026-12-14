"""Deterministic Architecture Tollgate Evaluator & Evidence Generator.

Implements Challenges 2, 3, and 4:
- Loads versioned machine-readable YAML rules and active exception records.
- Evaluates a solution manifest into four explicit outcomes:
  PASS, FAIL, EXCEPTION, and INSUFFICIENT_INFO (plus NOT_APPLICABLE).
- Emits a version-pinned JSON evidence bundle with SHA-256 content hashes,
  Git commit SHA, escalation routing, and specialist manual review checklists.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__:
    from .schema_validation import (
        SCHEMA_NAMES,
        SchemaValidationError,
        load_validated_yaml,
        schema_sha256,
    )
else:
    from schema_validation import (
        SCHEMA_NAMES,
        SchemaValidationError,
        load_validated_yaml,
        schema_sha256,
    )

REPO_ROOT = Path(__file__).resolve().parent.parent
VERDICT_PRECEDENCE = {
    "FAIL": 4,
    "INSUFFICIENT_INFO": 3,
    "EXCEPTION": 2,
    "PASS": 1,
    "NOT_APPLICABLE": 0,
}

EXIT_CODES = {"PASS": 0, "EXCEPTION": 0, "INSUFFICIENT_INFO": 2, "FAIL": 1}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_nested(obj: dict[str, Any], dotted_path: str) -> Any:
    cur: Any = obj
    for part in dotted_path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, (list, dict)) and not value:
        return True
    if isinstance(value, str) and value.strip().lower() in ("", "unknown", "tbd", "n/a"):
        return True
    return False


def eval_operator(actual: Any, operator: str, expected: Any) -> bool:
    if operator == "equals":
        return actual == expected
    if operator == "in":
        return actual in expected
    if operator == "gte":
        return isinstance(actual, (int, float)) and actual >= expected
    if operator == "lte":
        return isinstance(actual, (int, float)) and actual <= expected
    raise ValueError(f"Unsupported operator: {operator}")


def get_git_sha(repo_root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=repo_root,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "uncommitted"


def load_rule_pack(rules_dir: Path) -> tuple[dict[str, Any], list[tuple[dict[str, Any], str]], str]:
    pack_path = rules_dir / "pack.yaml"
    pack, pack_raw = load_validated_yaml(pack_path, "rule-pack.schema.json")

    rules: list[tuple[dict[str, Any], str]] = []
    pack_hasher = hashlib.sha256(pack_raw)
    for filename in pack["rules"]:
        rule_path = rules_dir / filename
        rule, rule_raw = load_validated_yaml(rule_path, "rule.schema.json")
        expected_id = "-".join(Path(filename).name.split("-")[:2])
        if rule["id"] != expected_id:
            raise SchemaValidationError(
                rule_path,
                [f"$: rule id {rule['id']} does not match filename prefix {expected_id}"],
                raw_bytes=rule_raw,
                data=rule,
            )
        pack_hasher.update(rule_raw)
        rules.append((rule, sha256_bytes(rule_raw)))

    return pack, rules, pack_hasher.hexdigest()


def load_exceptions(exceptions_dir: Path | None) -> list[dict[str, Any]]:
    if not exceptions_dir or not exceptions_dir.exists():
        return []
    return [
        load_validated_yaml(path, "exception.schema.json")[0]
        for path in sorted(exceptions_dir.glob("*.yaml"))
    ]


def find_valid_exception(
    exceptions: list[dict[str, Any]],
    submission_id: str,
    rule_id: str,
    now: datetime,
) -> dict[str, Any] | None:
    for exc in exceptions:
        if exc.get("submission_id") != submission_id or exc.get("rule_id") != rule_id:
            continue
        if exc.get("status") != "approved":
            continue
        expires_at = datetime.fromisoformat(exc["expires_at"].replace("Z", "+00:00"))
        if expires_at > now:
            days_left = (expires_at - now).days
            return {**exc, "days_until_expiry": days_left}
    return None


def rule_in_scope(rule: dict[str, Any], manifest: dict[str, Any]) -> bool:
    scope = rule.get("scope", {})
    if manifest.get("change_type") not in scope.get("change_types", []):
        return False
    if manifest.get("tier") not in scope.get("tiers", []):
        return False
    for cond in scope.get("conditions", []):
        actual = get_nested(manifest, cond["field"])
        if not eval_operator(actual, cond["operator"], cond["value"]):
            return False
    return True


def _schema_hashes() -> dict[str, str]:
    return {name: schema_sha256(name) for name in SCHEMA_NAMES}


def _empty_summary() -> dict[str, int]:
    return {name: 0 for name in VERDICT_PRECEDENCE}


def evaluate_submission(
    manifest_path: Path,
    rules_dir: Path,
    exceptions_dir: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    pack, rules, pack_sha = load_rule_pack(rules_dir)
    exceptions = load_exceptions(exceptions_dir)
    hashes = _schema_hashes()

    try:
        manifest, manifest_raw = load_validated_yaml(manifest_path, "manifest.schema.json")
        validation_errors: list[str] = []
        manifest_valid = True
    except SchemaValidationError as error:
        manifest_raw = error.raw_bytes or b""
        manifest = error.data if isinstance(error.data, dict) else None
        validation_errors = error.errors
        manifest_valid = False

    manifest_sha = sha256_bytes(manifest_raw)
    submission = manifest if isinstance(manifest, dict) else {}
    submission_evidence = {
        "submission_id": submission.get("submission_id", "unknown"),
        "service_name": submission.get("service_name", "unknown"),
        "owner_team": submission.get("owner_team", "unknown"),
        "change_type": submission.get("change_type", "unknown"),
        "tier": submission.get("tier", "unknown"),
        "manifest_sha256": manifest_sha,
        "raw_manifest_snapshot": manifest,
    }
    input_validation = {
        "valid": manifest_valid,
        "schema": "manifest.schema.json",
        "schema_sha256": hashes["manifest.schema.json"],
        "errors": validation_errors,
    }

    if not manifest_valid:
        return {
            "evidence_id": str(uuid.uuid4()),
            "evaluated_at": now.isoformat().replace("+00:00", "Z"),
            "git_commit_sha": get_git_sha(REPO_ROOT),
            "rule_pack": {
                "pack_id": pack["pack_id"],
                "version": pack["version"],
                "sha256": pack_sha,
            },
            "submission": submission_evidence,
            "overall_verdict": "INSUFFICIENT_INFO",
            "summary": _empty_summary(),
            "rule_results": [],
            "exceptions_applied": [],
            "manual_review_checklist": [],
            "input_validation": input_validation,
            "schemas": hashes,
            "escalation": {
                "action": "CLARIFICATION_REQUIRED",
                "assignee": submission.get("owner_team") or "Submitting Engineer",
                "reason": "Manifest failed schema validation",
            },
        }

    rule_results: list[dict[str, Any]] = []
    exceptions_applied: list[dict[str, Any]] = []
    manual_review_checklist: list[dict[str, Any]] = []
    overall = "PASS"

    for rule, rule_sha in rules:
        if not rule_in_scope(rule, manifest):
            rule_results.append({
                "rule_id": rule["id"],
                "rule_version": rule["version"],
                "rule_sha256": rule_sha,
                "domain": rule["domain"],
                "outcome": "NOT_APPLICABLE",
                "reason": "Submission outside rule scope.",
            })
            continue

        checked_inputs = {path: get_nested(manifest, path) for path in rule["required_inputs"]}
        missing = [path for path, val in checked_inputs.items() if is_missing(val)]

        failed_checks: list[dict[str, Any]] = []
        applied_exc: dict[str, Any] | None = None
        escalation: dict[str, Any] | None = None

        if missing:
            outcome = "INSUFFICIENT_INFO"
            escalation = {
                "action": "CLARIFICATION_REQUIRED",
                "assignee": manifest.get("owner_team", "Submitting Engineer"),
                "missing_fields": missing,
            }
        else:
            for chk in rule["checks"]:
                if any(
                    not eval_operator(
                        get_nested(manifest, condition["field"]),
                        condition["operator"],
                        condition["value"],
                    )
                    for condition in chk.get("when", [])
                ):
                    continue
                actual = get_nested(manifest, chk["field"])
                if not eval_operator(actual, chk["operator"], chk["value"]):
                    failed_checks.append({
                        "field": chk["field"],
                        "operator": chk["operator"],
                        "expected": chk["value"],
                        "actual": actual,
                    })

            if not failed_checks:
                outcome = "PASS"
            else:
                applied_exc = find_valid_exception(
                    exceptions, manifest["submission_id"], rule["id"], now
                )
                if applied_exc:
                    outcome = "EXCEPTION"
                    exceptions_applied.append(applied_exc)
                else:
                    outcome = "FAIL"
                    escalation = {
                        "action": "BLOCK_AND_ESCALATE",
                        **rule["escalation"],
                    }

        if VERDICT_PRECEDENCE[outcome] > VERDICT_PRECEDENCE[overall]:
            overall = outcome

        mr = rule.get("manual_review", {})
        mr_required = manifest.get("tier") in mr.get("required_for_tiers", []) or outcome == "EXCEPTION"
        if mr_required and mr:
            manual_review_checklist.append({
                "rule_id": rule["id"],
                "specialist_role": mr["specialist_role"],
                "required_artifact": mr["artifact"],
                "reason": (
                    "Verify compensating controls for active waiver."
                    if outcome == "EXCEPTION"
                    else mr["reason"]
                ),
            })

        rule_results.append({
            "rule_id": rule["id"],
            "rule_version": rule["version"],
            "rule_sha256": rule_sha,
            "domain": rule["domain"],
            "severity": rule["severity"],
            "adr_ref": rule["adr_ref"],
            "outcome": outcome,
            "checked_inputs": checked_inputs,
            "missing_inputs": missing,
            "failed_checks": failed_checks,
            "exception_id": applied_exc["exception_id"] if applied_exc else None,
            "escalation": escalation,
            "expected_outcome_guidance": rule["expected_outcomes"][outcome.lower()],
        })

    counts = {
        key: sum(1 for result in rule_results if result["outcome"] == key)
        for key in VERDICT_PRECEDENCE
    }
    return {
        "evidence_id": str(uuid.uuid4()),
        "evaluated_at": now.isoformat().replace("+00:00", "Z"),
        "git_commit_sha": get_git_sha(REPO_ROOT),
        "rule_pack": {
            "pack_id": pack["pack_id"],
            "version": pack["version"],
            "sha256": pack_sha,
        },
        "submission": submission_evidence,
        "overall_verdict": overall,
        "summary": counts,
        "rule_results": rule_results,
        "exceptions_applied": exceptions_applied,
        "manual_review_checklist": manual_review_checklist,
        "input_validation": input_validation,
        "schemas": hashes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic architecture tollgate checks.")
    parser.add_argument("manifest", type=Path, help="Path to solution manifest YAML")
    parser.add_argument(
        "--rules",
        type=Path,
        default=REPO_ROOT / "rules",
        help="Path to rules directory",
    )
    parser.add_argument(
        "--exceptions",
        type=Path,
        default=REPO_ROOT / "examples" / "exceptions",
        help="Path to exceptions directory",
    )
    parser.add_argument("--out", type=Path, default=None, help="Optional path to write JSON evidence")
    args = parser.parse_args()

    try:
        evidence = evaluate_submission(args.manifest, args.rules, args.exceptions)
        payload = json.dumps(evidence, indent=2)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(payload + "\n", encoding="utf-8")

        print(
            f"[{evidence['overall_verdict']}] {evidence['submission']['service_name']} "
            f"(pack v{evidence['rule_pack']['version']}, summary={evidence['summary']})"
        )
        return EXIT_CODES[evidence["overall_verdict"]]
    except SchemaValidationError as error:
        print(f"Schema validation failed: {error.path}", file=sys.stderr)
        for message in error.errors:
            print(message, file=sys.stderr)
        return 3
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
