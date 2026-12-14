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
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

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
    pack_raw = pack_path.read_bytes()
    pack = yaml.safe_load(pack_raw)

    rules: list[tuple[dict[str, Any], str]] = []
    pack_hasher = hashlib.sha256(pack_raw)
    for filename in pack["rules"]:
        rule_raw = (rules_dir / filename).read_bytes()
        pack_hasher.update(rule_raw)
        rules.append((yaml.safe_load(rule_raw), sha256_bytes(rule_raw)))

    return pack, rules, pack_hasher.hexdigest()


def load_exceptions(exceptions_dir: Path | None) -> list[dict[str, Any]]:
    if not exceptions_dir or not exceptions_dir.exists():
        return []
    return [yaml.safe_load(p.read_bytes()) for p in sorted(exceptions_dir.glob("*.yaml"))]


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
        if not exc.get("approver") or not exc.get("compensating_controls"):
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


def evaluate_submission(
    manifest_path: Path,
    rules_dir: Path,
    exceptions_dir: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    manifest_raw = manifest_path.read_bytes()
    manifest = yaml.safe_load(manifest_raw)
    manifest_sha = sha256_bytes(manifest_raw)

    pack, rules, pack_sha = load_rule_pack(rules_dir)
    exceptions = load_exceptions(exceptions_dir)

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

    counts = {k: sum(1 for r in rule_results if r["outcome"] == k) for k in VERDICT_PRECEDENCE}
    return {
        "evidence_id": str(uuid.uuid4()),
        "evaluated_at": now.isoformat().replace("+00:00", "Z"),
        "git_commit_sha": get_git_sha(rules_dir.parent),
        "rule_pack": {
            "pack_id": pack["pack_id"],
            "version": pack["version"],
            "sha256": pack_sha,
        },
        "submission": {
            "submission_id": manifest["submission_id"],
            "service_name": manifest["service_name"],
            "owner_team": manifest["owner_team"],
            "change_type": manifest["change_type"],
            "tier": manifest["tier"],
            "manifest_sha256": manifest_sha,
            "raw_manifest_snapshot": manifest,
        },
        "overall_verdict": overall,
        "summary": counts,
        "rule_results": rule_results,
        "exceptions_applied": exceptions_applied,
        "manual_review_checklist": manual_review_checklist,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic architecture tollgate checks.")
    parser.add_argument("manifest", type=Path, help="Path to solution manifest YAML")
    parser.add_argument("--rules", type=Path, default=Path("rules"), help="Path to rules directory")
    parser.add_argument(
        "--exceptions",
        type=Path,
        default=Path("examples/exceptions"),
        help="Path to exceptions directory",
    )
    parser.add_argument("--out", type=Path, default=None, help="Optional path to write JSON evidence")
    args = parser.parse_args()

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


if __name__ == "__main__":
    sys.exit(main())
