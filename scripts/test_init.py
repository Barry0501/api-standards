"""Tests for scripts/init.py: one-command setup of a service repo."""
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
STANDARDS = SCRIPTS.parent
VERSION = (STANDARDS / "VERSION").read_text().strip()


def init(root, *args):
    p = subprocess.run([sys.executable, str(SCRIPTS / "init.py"), "--root", str(root), "--repo", "acme/api-standards", *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def test_creates_everything_and_sync_check_passes(tmp_path):
    code, out = init(tmp_path, "--tenancy", "single", "--ci")
    assert code == 0, out
    for rel in ("api-standards/config.yaml", "api-standards/errors.yaml", "api-standards/common.yaml", "AGENTS.md", "CLAUDE.md",
                ".github/pull_request_template.md", ".github/CODEOWNERS", ".github/workflows/api-standards.yml"):
        assert (tmp_path / rel).exists(), rel
    config = (tmp_path / "api-standards/config.yaml").read_text()
    assert f"standards_version: {VERSION}" in config and "standards_repo: acme/api-standards" in config
    assert "tenancy: single" in config
    ci = (tmp_path / ".github/workflows/api-standards.yml").read_text()
    assert "acme/api-standards" in ci and "my-org" not in ci and f"@{VERSION}" in ci
    # the copies are in step with the standards, and the config is accepted by the checker
    p = subprocess.run([sys.executable, str(SCRIPTS / "sync_copies.py"), "--check", "--repo", "acme/api-standards",
                        "--ref", VERSION, "--root", str(tmp_path)], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    sys.path.insert(0, str(SCRIPTS))
    import project_config

    cfg, _ = project_config.load_full(tmp_path / "api-standards/config.yaml")
    assert cfg["tenancy"] == "single" and cfg["standards_version"] == VERSION


def test_second_run_changes_nothing(tmp_path):
    init(tmp_path, "--tenancy", "multi")
    before = {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()}
    code, out = init(tmp_path, "--tenancy", "multi")
    assert code == 0, out
    assert {p: p.read_text() for p in tmp_path.rglob("*") if p.is_file()} == before
    assert "already exists" in out


def test_never_overwrites_an_existing_config(tmp_path):
    (tmp_path / "api-standards.config.yaml").write_text("# mine\n")
    code, out = init(tmp_path)  # no --tenancy needed when the config exists
    assert code == 0, out
    assert (tmp_path / "api-standards.config.yaml").read_text() == "# mine\n"


def test_tenancy_is_required_for_a_new_config(tmp_path):
    code, out = init(tmp_path)
    assert code == 2 and "--tenancy" in out
    assert not (tmp_path / "api-standards/config.yaml").exists()


def test_existing_claude_md_is_kept_and_gets_the_block_once(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("# My service\n\nUse sqlx.\n")
    assert init(tmp_path, "--tenancy", "multi")[0] == 0
    assert init(tmp_path, "--tenancy", "multi")[0] == 0
    text = (tmp_path / "CLAUDE.md").read_text()
    assert "Use sqlx." in text and "# My service" in text
    assert text.count("api-standards-setup:begin") == 1
    # with no AGENTS.md the guide went into CLAUDE.md itself, so there is nothing to import
    assert not (tmp_path / "AGENTS.md").exists() and "@AGENTS.md" not in text


def test_bad_repo_is_refused(tmp_path):
    p = subprocess.run([sys.executable, str(SCRIPTS / "init.py"), "--root", str(tmp_path), "--repo", "nonsense",
                        "--tenancy", "multi"], capture_output=True, text=True)
    assert p.returncode == 2


def test_gitignore_gets_the_output_folders_once_and_keeps_existing_lines(tmp_path):
    (tmp_path / ".gitignore").write_text("target/\n")
    assert init(tmp_path, "--tenancy", "multi")[0] == 0
    assert init(tmp_path, "--tenancy", "multi")[0] == 0
    lines = (tmp_path / ".gitignore").read_text().splitlines()
    assert "target/" in lines and lines.count("findings/") == 1 and lines.count("api-standards/out/") == 1
