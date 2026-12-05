"""Custom checks for Schemathesis 4.x (contract tests run against the real API).

Loaded via environment variable: SCHEMATHESIS_HOOKS=contract_checks.hooks
  st run api/openapi.yaml --url http://localhost:8080 --checks all

Group 1 (runs in the required CI step):
  x_request_id_present        HDR-001
  trace_id_matches_request_id ERR-005
  error_body_format           ERR-001 (complements the default schema check)
  json_content_type_utf8      HDR-002
Group 2 (runs in the warning step; does not block merge if an exception exists):
  cache_control_no_store      HDR-006 — enabled only when STANDARDS_GROUP2=1

Note: written against the Schemathesis 4 check API (ctx, response, case). Re-check
the function signatures when upgrading Schemathesis.
"""
import json
import os

import schemathesis

GROUP2 = os.environ.get("STANDARDS_GROUP2") == "1"


def _header(response, name: str):
    headers = getattr(response, "headers", {}) or {}
    for key, value in headers.items():
        if key.lower() == name.lower():
            if isinstance(value, (list, tuple)):
                return value[0] if value else None
            return value
    return None


def _json(response):
    try:
        return response.json()
    except Exception:  # noqa: BLE001 - body is not JSON
        text = getattr(response, "text", None)
        try:
            return json.loads(text) if text else None
        except Exception:  # noqa: BLE001
            return None


def _status(response) -> int:
    return int(getattr(response, "status_code", 0))


if not GROUP2:

    @schemathesis.check
    def x_request_id_present(ctx, response, case):
        if not _header(response, "X-Request-Id"):
            raise AssertionError("HDR-001: response is missing the X-Request-Id header (api-standards/docs/rules.md#hdr-001)")

    @schemathesis.check
    def trace_id_matches_request_id(ctx, response, case):
        if _status(response) < 400:
            return
        body = _json(response) or {}
        trace_id = (body.get("error") or {}).get("trace_id") if isinstance(body, dict) else None
        header = _header(response, "X-Request-Id")
        if trace_id != header:
            raise AssertionError(f"ERR-005: trace_id ({trace_id}) differs from X-Request-Id ({header}) (api-standards/docs/rules.md#err-005)")

    @schemathesis.check
    def error_body_format(ctx, response, case):
        if _status(response) < 400:
            return
        body = _json(response)
        err = body.get("error") if isinstance(body, dict) else None
        missing = [k for k in ("code", "message", "details", "trace_id") if not isinstance(err, dict) or k not in err]
        if missing:
            raise AssertionError(f"ERR-001: error body is missing {', '.join(missing)} (api-standards/docs/rules.md#err-001)")
        if not isinstance(err["details"], list):
            raise AssertionError("ERR-001: details must be an array (api-standards/docs/rules.md#err-001)")

    @schemathesis.check
    def json_content_type_utf8(ctx, response, case):
        if _status(response) == 204:
            return
        ct = (_header(response, "Content-Type") or "").lower().replace(" ", "")
        if ct != "application/json;charset=utf-8":
            raise AssertionError(f"HDR-002: Content-Type must be application/json; charset=utf-8, got '{ct}' (api-standards/docs/rules.md#hdr-002)")

else:

    @schemathesis.check
    def cache_control_no_store(ctx, response, case):
        operation = getattr(case, "operation", None)
        definition = getattr(operation, "definition", None)
        raw = getattr(definition, "raw", {}) if definition is not None else {}
        if isinstance(raw, dict) and raw.get("security") == [] and raw.get("x-public") is True:
            return
        cc = (_header(response, "Cache-Control") or "").lower()
        if "no-store" not in cc:
            raise AssertionError("HDR-006: responses from authenticated endpoints should have Cache-Control: no-store (api-standards/docs/rules.md#hdr-006)")
