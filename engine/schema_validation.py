"""Schema-validated YAML loading for governance inputs."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = REPO_ROOT / "schemas"
SCHEMA_NAMES = (
    "rule-pack.schema.json",
    "rule.schema.json",
    "manifest.schema.json",
    "exception.schema.json",
)


class SchemaValidationError(Exception):
    def __init__(
        self,
        path: Path,
        errors: list[str],
        *,
        raw_bytes: bytes | None = None,
        data: Any = None,
    ) -> None:
        self.path = path
        self.errors = errors
        self.raw_bytes = raw_bytes
        self.data = data
        super().__init__(f"{path}: {'; '.join(errors)}")


@lru_cache(maxsize=None)
def _validator(schema_name: str) -> Draft202012Validator:
    schema_path = SCHEMAS_DIR / schema_name
    schema = json.loads(schema_path.read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def schema_sha256(schema_name: str) -> str:
    return hashlib.sha256((SCHEMAS_DIR / schema_name).read_bytes()).hexdigest()


def load_validated_yaml(path: Path, schema_name: str) -> tuple[dict[str, Any], bytes]:
    raw_bytes = path.read_bytes()
    try:
        data = yaml.safe_load(raw_bytes)
    except yaml.YAMLError as exc:
        raise SchemaValidationError(
            path,
            [f"$: YAML syntax error: {exc}"],
            raw_bytes=raw_bytes,
        ) from exc

    errors = []
    for error in _validator(schema_name).iter_errors(data):
        location = ".".join(str(part) for part in error.absolute_path) or "$"
        errors.append((location, f"{location}: {error.message}"))
    if errors:
        raise SchemaValidationError(
            path,
            [message for _, message in sorted(errors, key=lambda item: (item[0], item[1]))],
            raw_bytes=raw_bytes,
            data=data,
        )
    return data, raw_bytes
