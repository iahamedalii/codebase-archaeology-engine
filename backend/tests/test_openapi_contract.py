import json
import re
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient

SPEC = Path(__file__).resolve().parent.parent / "openapi" / "openapi.json"
PREFIX = "/api/v1"


def _documented() -> set[tuple[str, str]]:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    return {
        (method.upper(), PREFIX + path) for path, item in spec["paths"].items() for method in item
    }


def _braces(rule: str) -> str:
    """Flask writes a path parameter ``<uuid:name>``; OpenAPI writes it ``{name}``."""
    return re.sub(r"<(?:[a-z]+:)?([a-z_]+)>", r"{\1}", rule)


def _implemented(app: Flask) -> set[tuple[str, str]]:
    return {
        (method, _braces(rule.rule))
        for rule in app.url_map.iter_rules()
        if rule.rule.startswith(PREFIX)
        for method in (rule.methods or set()) - {"HEAD", "OPTIONS"}
    }


def test_every_api_route_is_documented_and_vice_versa(app: Flask) -> None:
    assert _implemented(app) == _documented()


def test_error_envelope_schema_lists_the_fields_the_code_emits() -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    required = spec["components"]["schemas"]["ErrorEnvelope"]["properties"]["error"]["required"]
    assert set(required) == {"code", "message", "details", "correlation_id"}


def test_health_schema_requires_the_commit_field_the_code_emits(client: FlaskClient) -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    health = spec["components"]["schemas"]["Health"]
    body = client.get(f"{PREFIX}/health").get_json()
    assert set(health["required"]) == set(body)
    assert set(health["properties"]) == set(body)
