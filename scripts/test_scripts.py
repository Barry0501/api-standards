"""Tests for the check scripts. Run: python3 -m pytest scripts/ -q"""
import json
import subprocess
import sys

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(script, *args):
    p = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


# ---------- check_migrations ----------

GOOD_SQL = """
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    total_amount BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL, created_by TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL, updated_by TEXT NOT NULL,
    deleted_at TIMESTAMPTZ, version INT NOT NULL DEFAULT 1,
    CONSTRAINT orders_amount_ck CHECK (total_amount >= 0)
);
CREATE TABLE audit_logs (id BIGSERIAL PRIMARY KEY, payload JSONB);
"""


def test_migrations_pass(tmp_path):
    (tmp_path / "001_init.sql").write_text(GOOD_SQL)
    (tmp_path / ".audit-exempt").write_text("audit_logs  # technical table\n")
    code, out = run("check_migrations.py", "--dir", tmp_path, "--exempt", tmp_path / ".audit-exempt")
    assert code == 0, out


def test_migrations_missing_columns(tmp_path):
    (tmp_path / "001_init.sql").write_text(GOOD_SQL)
    (tmp_path / "002_vouchers.sql").write_text("CREATE TABLE payment_vouchers (id TEXT PRIMARY KEY, amount BIGINT);")
    code, out = run("check_migrations.py", "--dir", tmp_path)
    assert code == 1
    assert "payment_vouchers" in out and "tenant_id" in out
    assert "audit_logs" in out  # without an exemption file, technical tables are reported too


def test_migrations_drop_column_detected(tmp_path):
    (tmp_path / "001_init.sql").write_text(GOOD_SQL)
    (tmp_path / ".audit-exempt").write_text("audit_logs\n")
    (tmp_path / "003_drop.sql").write_text("ALTER TABLE orders DROP COLUMN deleted_at;")
    code, out = run("check_migrations.py", "--dir", tmp_path, "--exempt", tmp_path / ".audit-exempt")
    assert code == 1 and "deleted_at" in out


def test_migrations_single_tenant_does_not_require_tenant_id(tmp_path):
    (tmp_path / "001_init.sql").write_text(
        "CREATE TABLE notes (id TEXT PRIMARY KEY, created_at TIMESTAMPTZ, created_by TEXT,"
        " updated_at TIMESTAMPTZ, updated_by TEXT, deleted_at TIMESTAMPTZ, version INT);"
    )
    code, out = run("check_migrations.py", "--dir", tmp_path)
    assert code == 1 and "tenant_id" in out  # default is multi-tenant
    (tmp_path / "cfg.yaml").write_text("version: 1\ntenancy: single\n")
    code, out = run("check_migrations.py", "--dir", tmp_path, "--config", tmp_path / "cfg.yaml")
    assert code == 0, out


def test_migrations_single_tenant_still_requires_audit_columns(tmp_path):
    (tmp_path / "001_init.sql").write_text("CREATE TABLE notes (id TEXT PRIMARY KEY, created_at TIMESTAMPTZ);")
    (tmp_path / "cfg.yaml").write_text("version: 1\ntenancy: single\n")
    code, out = run("check_migrations.py", "--dir", tmp_path, "--config", tmp_path / "cfg.yaml")
    assert code == 1 and "updated_by" in out and "tenant_id" not in out


def test_migrations_invalid_config_fails(tmp_path):
    (tmp_path / "001_init.sql").write_text(GOOD_SQL)
    (tmp_path / "cfg.yaml").write_text("version: 1\ntenancy: none\n")
    code, out = run("check_migrations.py", "--dir", tmp_path, "--config", tmp_path / "cfg.yaml")
    assert code == 1 and "tenancy" in out


# ---------- project_config ----------


def test_config_missing_file_uses_defaults(tmp_path):
    code, out = run("project_config.py", "--config", tmp_path / "absent.yaml")
    assert code == 0 and '"tenancy": "multi"' in out


def test_config_unknown_key_fails(tmp_path):
    (tmp_path / "cfg.yaml").write_text("version: 1\ntenency: single\n")
    code, out = run("project_config.py", "--config", tmp_path / "cfg.yaml")
    assert code == 1 and "tenency" in out


def test_config_rejects_bad_allowlist_word(tmp_path):
    (tmp_path / "cfg.yaml").write_text("version: 1\nplural_allowlist: [Personnel, '\"x']\n")
    code, out = run("project_config.py", "--config", tmp_path / "cfg.yaml")
    assert code == 1 and "plural_allowlist" in out


def test_config_emits_ruleset(tmp_path):
    (tmp_path / "cfg.yaml").write_text("version: 1\nplural_allowlist: [personnel, personnel, equipment-pool]\n")
    out_file = tmp_path / "ruleset.project.mjs"
    code, out = run("project_config.py", "--config", tmp_path / "cfg.yaml", "--emit-ruleset", out_file)
    assert code == 0, out
    text = out_file.read_text()
    assert 'from "./rules.mjs"' in text
    assert '{"plural_allowlist": ["equipment-pool", "personnel"]}' in text


@pytest.mark.parametrize("version", ["version: 1\n", "version: 2\nstandards_version: v1.1.0\n"])
def test_config_session_cookie_name(tmp_path, version):
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text(version + "session_cookie_name: duantet_session\n")
    out_file = tmp_path / "ruleset.project.mjs"
    code, out = run("project_config.py", "--config", cfg, "--emit-ruleset", out_file)
    assert code == 0, out
    assert '"session_cookie_name": "duantet_session"' in out_file.read_text()
    cfg.write_text(version + "session_cookie_name: __Host-duantet\n")
    code, out = run("project_config.py", "--config", cfg)
    assert code == 1 and "session_cookie_name" in out


# ---------- check_error_codes ----------

CATALOG = """
codes:
  NOT_FOUND: { http: 404, meaning: x }
  ORDER_ALREADY_SHIPPED: { http: 409, meaning: x }
"""


def test_error_codes_pass(tmp_path):
    (tmp_path / "catalog.yaml").write_text(CATALOG)
    src = tmp_path / "src"
    src.mkdir()
    (src / "orders.rs").write_text('fn f() -> ApiError { ApiError::conflict("ORDER_ALREADY_SHIPPED", "Already shipped") }')
    code, out = run("check_error_codes.py", "--catalog", tmp_path / "catalog.yaml", "--spec", ROOT / "examples/orders.openapi.yaml", "--src", src)
    assert code == 0, out


def test_error_codes_unknown_and_bad_case(tmp_path):
    (tmp_path / "catalog.yaml").write_text(CATALOG)
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.rs").write_text('ApiError::new(409, "VOUCHER_LOCKED", "x"); ApiError::not_found("orderMissing");')
    code, out = run("check_error_codes.py", "--catalog", tmp_path / "catalog.yaml", "--src", src)
    assert code == 1
    assert "VOUCHER_LOCKED" in out and "orderMissing" in out


def test_error_codes_removed_from_catalog(tmp_path):
    (tmp_path / "base.yaml").write_text(CATALOG)
    (tmp_path / "head.yaml").write_text("codes:\n  NOT_FOUND: { http: 410, meaning: x }\n")
    code, out = run("check_error_codes.py", "--catalog", tmp_path / "head.yaml", "--base-catalog", tmp_path / "base.yaml")
    assert code == 1
    assert "ORDER_ALREADY_SHIPPED" in out and "404 → 410" in out


SHARED = ROOT / "errors" / "catalog.yaml"


def test_error_codes_shared_codes_come_from_api_standards(tmp_path):
    # the service catalog holds only its own codes; NOT_FOUND comes from the shared catalog
    (tmp_path / "catalog.yaml").write_text("codes:\n  ORDER_ALREADY_SHIPPED: { http: 409, meaning: x }\n")
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.rs").write_text('ApiError::not_found("NOT_FOUND"); ApiError::conflict("ORDER_ALREADY_SHIPPED", "x");')
    args = ["--catalog", tmp_path / "catalog.yaml", "--src", src]
    code, out = run("check_error_codes.py", *args)
    assert code == 1 and "NOT_FOUND" in out  # without the shared catalog it is unknown
    code, out = run("check_error_codes.py", "--shared-catalog", SHARED, *args)
    assert code == 0, out


def test_error_codes_service_may_not_redefine_shared_code(tmp_path):
    (tmp_path / "catalog.yaml").write_text("codes:\n  NOT_FOUND: { http: 410, meaning: x }\n")
    code, out = run("check_error_codes.py", "--shared-catalog", SHARED, "--catalog", tmp_path / "catalog.yaml")
    assert code == 1 and "NOT_FOUND" in out and "410" in out


def test_error_codes_old_full_copy_still_passes(tmp_path):
    # a service that copied the shared catalog before this change keeps passing, with a note
    (tmp_path / "catalog.yaml").write_text(SHARED.read_text())
    code, out = run("check_error_codes.py", "--shared-catalog", SHARED, "--catalog", tmp_path / "catalog.yaml")
    assert code == 0, out
    assert "remove it there" in out


def test_error_codes_missing_service_catalog_is_allowed(tmp_path):
    code, out = run("check_error_codes.py", "--shared-catalog", SHARED, "--catalog", tmp_path / "absent.yaml")
    assert code == 0, out


def test_shared_catalog_has_no_business_codes():
    import yaml

    codes = yaml.safe_load(SHARED.read_text())["codes"]
    assert not [c for c in codes if c.startswith("ORDER_")], "business example codes belong in docs/catalog.example.yaml"


# ---------- sync_copies ----------


def sync(root, *args, ref="v1.1.0"):
    return run("sync_copies.py", "--repo", "acme/api-standards", "--ref", ref, "--root", root, *args)


def test_sync_creates_copies_then_check_passes(tmp_path):
    code, out = sync(tmp_path, "--check")
    assert code == 1 and "is missing" in out
    code, out = sync(tmp_path, "--write")
    assert code == 0, out
    code, out = sync(tmp_path, "--check")
    assert code == 0, out
    template = (tmp_path / ".github" / "pull_request_template.md").read_text()
    assert "github.com/acme/api-standards/blob/v1.1.0/docs/rules.md#url-003" in template
    assert "my-org" not in template
    assert "@acme/backend-leads" in (tmp_path / ".github" / "CODEOWNERS").read_text()


def test_sync_project_text_outside_block_is_kept_and_allowed(tmp_path):
    sync(tmp_path, "--write")
    agents = tmp_path / "AGENTS.md"
    agents.write_text(agents.read_text() + "\n## Project notes\nUse sqlx.\n")
    code, out = sync(tmp_path, "--check")
    assert code == 0, out
    code, out = sync(tmp_path, "--write", ref="v1.2.0")
    assert code == 0, out
    text = agents.read_text()
    assert "ref=v1.2.0" in text and "Use sqlx." in text


def test_sync_detects_edit_inside_block_and_version_bump(tmp_path):
    sync(tmp_path, "--write")
    agents = tmp_path / "AGENTS.md"
    agents.write_text(agents.read_text().replace("Spec first, code second", "Code first"))
    code, out = sync(tmp_path, "--check")
    assert code == 1 and "edited inside the managed block" in out
    sync(tmp_path, "--write")
    code, out = sync(tmp_path, "--check", ref="v1.2.0")
    assert code == 1 and "managed at v1.1.0, CI uses v1.2.0" in out


def test_sync_old_full_copy_is_wrapped_not_lost(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# Old copy\nProject rule: use sqlx.\n")
    code, out = sync(tmp_path, "--check")
    assert code == 1 and "no api-standards:begin/end markers" in out
    sync(tmp_path, "--write")
    text = (tmp_path / "AGENTS.md").read_text()
    assert text.count("api-standards:begin") == 1 and "Project rule: use sqlx." in text


def test_sync_codeowners_requires_owner_for_protected_paths(tmp_path):
    sync(tmp_path, "--write")
    owners = tmp_path / ".github" / "CODEOWNERS"
    owners.write_text("\n".join(l for l in owners.read_text().splitlines() if "api-standards.config.yaml" not in l) + "\n")
    code, out = sync(tmp_path, "--check")
    assert code == 1 and "/api-standards.config.yaml" in out
    sync(tmp_path, "--write")
    code, out = sync(tmp_path, "--check")
    assert code == 0, out


def test_sync_codeowners_requires_owner_for_each_configured_spec(tmp_path):
    (tmp_path / "api-standards.config.yaml").write_text(
        "version: 2\nstandards_version: v1.1.0\nspecs:\n  - {name: public, path: api/public/openapi.yaml}\n")
    sync(tmp_path, "--write")
    owners = tmp_path / ".github" / "CODEOWNERS"
    assert "/api/public/openapi.yaml" in owners.read_text() and "/api/openapi.yaml" not in owners.read_text()
    code, out = sync(tmp_path, "--check")
    assert code == 0, out
    owners.write_text("\n".join(l for l in owners.read_text().splitlines() if "public/openapi" not in l) + "\n")
    code, out = sync(tmp_path, "--check")
    assert code == 1 and "/api/public/openapi.yaml" in out


def test_sync_common_schema_must_be_identical(tmp_path):
    sync(tmp_path, "--write")
    common = tmp_path / "api" / "common.yaml"
    common.write_text(common.read_text() + "\n# local edit\n")
    code, out = sync(tmp_path, "--check")
    assert code == 1 and "GEN-002" in out


# ---------- check_exceptions ----------

def spectral_result(code, severity, path):
    return {"code": code, "severity": severity, "message": "m", "path": path}


EXC = """
exceptions:
  - id: EXC-001
    rule: hdr-005
    target: paths./v1/tenant-settings.put
    reason: r
    risk: r
    plan: p
    approved_by: backend-lead
    review_date: 2027-06-01
"""


def test_exceptions_warn_with_entry_passes(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps([spectral_result("hdr-005", 1, ["paths", "/v1/tenant-settings", "put"])]))
    (tmp_path / "e.yaml").write_text(EXC)
    code, out = run("check_exceptions.py", "--results", tmp_path / "r.json", "--exceptions", tmp_path / "e.yaml", "--today", "2026-12-05")
    assert code == 0, out


def test_exceptions_warn_without_entry_fails(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps([spectral_result("hdr-004", 1, ["paths", "/v1/orders", "post"])]))
    (tmp_path / "e.yaml").write_text(EXC)
    code, out = run("check_exceptions.py", "--results", tmp_path / "r.json", "--exceptions", tmp_path / "e.yaml", "--today", "2026-12-05")
    assert code == 1 and "hdr-004" in out


def test_exceptions_expired_fails(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps([spectral_result("hdr-005", 1, ["paths", "/v1/tenant-settings", "put"])]))
    (tmp_path / "e.yaml").write_text(EXC)
    code, out = run("check_exceptions.py", "--results", tmp_path / "r.json", "--exceptions", tmp_path / "e.yaml", "--today", "2027-07-01")
    assert code == 1 and "past its review date" in out


def test_exceptions_group1_never_passes(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps([spectral_result("url-002", 0, ["paths", "/Orders"])]))
    code, out = run("check_exceptions.py", "--results", tmp_path / "r.json")
    assert code == 1 and "Group 1" in out


def test_exceptions_info_only_passes(tmp_path):
    (tmp_path / "r.json").write_text(json.dumps([spectral_result("url-008", 2, ["paths", "/v1/a"])]))
    code, out = run("check_exceptions.py", "--results", tmp_path / "r.json")
    assert code == 0, out


def test_error_codes_const_module(tmp_path):
    (tmp_path / "catalog.yaml").write_text(CATALOG)
    src = tmp_path / "src"
    src.mkdir()
    (src / "e.rs").write_text(
        'pub mod codes {\n    pub const NOT_FOUND: &str = "NOT_FOUND";\n    pub const VOUCHER_LOCKED: &str = "VOUCHER_LOCKED";\n}\n'
        'pub mod issues {\n    pub const REQUIRED: &str = "REQUIRED";\n}\n'
    )
    code, out = run("check_error_codes.py", "--catalog", tmp_path / "catalog.yaml", "--src", src)
    assert code == 1 and "VOUCHER_LOCKED" in out and "REQUIRED" not in out
