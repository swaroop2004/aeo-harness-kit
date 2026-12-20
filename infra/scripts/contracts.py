"""Shared versioned JSON Schema validation for CLI operations."""
import json
from common import ROOT
from jsonschema import Draft202012Validator


def validate(kind, value):
    schema = json.loads((ROOT / 'infra' / 'schemas' / f'{kind}.schema.json').read_text(encoding='utf-8'))
    errors = sorted(Draft202012Validator(schema).iter_errors(value), key=lambda e: str(list(e.path)))
    return [f"{'.'.join(map(str, e.path)) or '$'}: {e.message}" for e in errors]


def require_valid(kind, value):
    errors = validate(kind, value)
    if errors:
        raise ValueError('; '.join(errors))
    return value
