"""Where a service keeps the files of api-standards: one folder, api-standards/, for a service set up now; the old
places for one that was set up before (it has api-standards.config.yaml at its root)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import check
import project_config
import sync_copies

SCRIPTS = Path(__file__).resolve().parent
REPO = "acme/api-standards"
NEW = ("api-standards/config.yaml", "api-standards/errors.yaml", "api-standards/common.yaml")
OLD = ("api-standards.config.yaml", "errors/catalog.yaml", "api/common.yaml")


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.test", *args], check=True,
                   capture_output=True)


def init(root: Path, *args: str):
    p = subprocess.run([sys.executable, str(SCRIPTS / "init.py"), "--root", str(root), "--repo", REPO, *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def copies(root: Path):
    ref = "v" + (SCRIPTS.parent / "VERSION").read_text().strip().lstrip("v")
    return subprocess.run([sys.executable, str(SCRIPTS / "sync_copies.py"), "--check", "--repo", REPO, "--ref", ref,
                           "--root", str(root)], capture_output=True, text=True)


def test_a_new_service_keeps_the_files_in_one_folder(tmp_path):
    code, out = init(tmp_path, "--tenancy", "single", "--ci")
    assert code == 0, out
    for rel in NEW:
        assert (tmp_path / rel).is_file(), rel
    for rel in OLD + ("api", "errors", "standards"):
        assert not (tmp_path / rel).exists(), rel
    for rel in ("AGENTS.md", "CLAUDE.md", ".github/CODEOWNERS", ".github/pull_request_template.md",
                ".github/workflows/api-standards.yml"):
        assert (tmp_path / rel).is_file(), rel   # a tool reads these from a fixed place
    assert "api-standards/out/" in (tmp_path / ".gitignore").read_text().split()
    assert "api-standards.config.yaml" not in (tmp_path / ".github/workflows/api-standards.yml").read_text()
    assert "api-standards/common.yaml" in (tmp_path / "CLAUDE.md").read_text()
    owners = sync_copies.patterns((tmp_path / ".github/CODEOWNERS").read_text())
    for path in ("config.yaml", "errors.yaml", "waivers.yaml", "breaking-changes.yaml"):
        assert f"/api-standards/{path}" in owners, path
    cfg, _ = project_config.load_full(project_config.config_path(tmp_path))
    assert cfg["paths"]["catalog"] == "api-standards/errors.yaml"
    assert cfg["paths"]["waivers"] == "api-standards/waivers.yaml"
    p = copies(tmp_path)
    assert p.returncode == 0, p.stdout + p.stderr
    p = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), "--root", str(tmp_path), "--stage", "copies"],
                       capture_output=True, text=True)
    assert "ENG-003" not in p.stdout and "GEN-002" not in p.stdout, p.stdout + p.stderr   # GEN-001: no spec yet
    # findings/ does not move: tier 2 writes its own findings there for the same gate (docs/design.md, section 1)
    assert (tmp_path / "findings").is_dir() and not (tmp_path / "api-standards/out").exists()
    assert "findings/" in (tmp_path / ".gitignore").read_text().split()


def test_a_service_set_up_before_keeps_its_places(tmp_path):
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\nstandards_version: v1.10.0\ntenancy: single\n")
    code, out = init(tmp_path)
    assert code == 0, out
    assert (tmp_path / "errors/catalog.yaml").is_file() and (tmp_path / "api/common.yaml").is_file()
    assert not (tmp_path / "api-standards").exists()
    owners = sync_copies.patterns((tmp_path / ".github/CODEOWNERS").read_text())
    for path in ("/api-standards.config.yaml", "/errors/catalog.yaml", "/standards/waivers.yaml",
                 "/standards/breaking-changes.yaml"):
        assert path in owners, path
    assert not [p for p in owners if p.startswith("/api-standards/")]
    assert ".api-standards/" in (tmp_path / ".gitignore").read_text().split()
    cfg, _ = project_config.load_full(project_config.config_path(tmp_path))
    assert cfg["paths"]["catalog"] == "errors/catalog.yaml"
    assert project_config.output_dir(tmp_path) == Path(".api-standards")


def test_two_configs_are_refused(tmp_path):
    init(tmp_path, "--tenancy", "single")
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\n")
    with pytest.raises(project_config.ConfigError, match="keep one"):
        project_config.config_path(tmp_path)
    for script in ("check.py", "init.py"):
        p = subprocess.run([sys.executable, str(SCRIPTS / script), "--root", str(tmp_path)], capture_output=True,
                           text=True)
        assert p.returncode == 2 and "keep one" in p.stdout + p.stderr, script + p.stdout + p.stderr


def test_output_goes_into_the_folder_of_the_service(tmp_path):
    assert project_config.output_dir(tmp_path) == Path(".api-standards")   # not set up: nothing changes
    init(tmp_path, "--tenancy", "single")
    assert project_config.output_dir(tmp_path) == Path("api-standards/out")


def test_a_checkout_of_the_conventions_in_the_folder_is_not_written_into(tmp_path):
    (tmp_path / "api-standards").mkdir()
    (tmp_path / "api-standards" / "VERSION").write_text("v1.0.0\n")
    code, out = init(tmp_path, "--tenancy", "single")
    assert code == 2 and "checkout" in out, out
    assert not (tmp_path / "api-standards/config.yaml").exists()


@pytest.mark.parametrize("url", ["git@github.com:Acme-Shop/orders.git", "https://github.com/Acme-Shop/orders"])
def test_code_owners_are_named_after_the_service_not_the_conventions(tmp_path, url):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "remote", "add", "origin", url)
    code, out = init(tmp_path, "--tenancy", "single")
    assert code == 0, out
    text = (tmp_path / ".github/CODEOWNERS").read_text()
    assert "@Acme-Shop/backend-leads" in text and "@acme/" not in text and "@Acme-Shop/backend-leads" in out


def test_code_owners_without_a_remote_stay_placeholders(tmp_path):
    code, out = init(tmp_path, "--tenancy", "single")
    assert code == 0 and "@my-org/backend-leads" in (tmp_path / ".github/CODEOWNERS").read_text(), out


def test_released_codes_are_still_compared_after_a_service_moves_its_files(tmp_path):
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\nstandards_version: v1.10.0\ntenancy: single\n")
    (tmp_path / "errors").mkdir()
    (tmp_path / "errors/catalog.yaml").write_text("codes:\n  ORDER_CLOSED: {status: 409, message: closed}\n")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "before")
    (tmp_path / "api-standards").mkdir()
    (tmp_path / "api-standards.config.yaml").rename(tmp_path / "api-standards/config.yaml")
    (tmp_path / "errors/catalog.yaml").unlink()
    (tmp_path / "api-standards/errors.yaml").write_text("codes: {}\n")
    cfg, _ = project_config.load_full(tmp_path / "api-standards/config.yaml")
    ctx = check.Ctx(tmp_path, cfg, [], tmp_path / "work", None, {})
    ctx.config_path = tmp_path / "api-standards/config.yaml"
    (tmp_path / "work").mkdir()
    found = json.dumps(check.stage_catalog(ctx))
    assert "ERR-003" in found and "ORDER_CLOSED" in found, found


@pytest.mark.parametrize("name,text", [("errors/catalog.yaml", "codes: {}\n"), ("standards/waivers.yaml", "waivers: []\n"),
                                       ("standards/breaking-changes.yaml", "approvals: []\n"),
                                       ("api/common.yaml", (SCRIPTS.parent / "schemas/v1/common.yaml").read_text())])
def test_a_service_on_the_defaults_without_a_config_keeps_its_places(tmp_path, name, text):
    (tmp_path / name).parent.mkdir(parents=True)
    (tmp_path / name).write_text(text)
    code, out = init(tmp_path, "--tenancy", "single")
    assert code == 0, out
    assert (tmp_path / "api-standards.config.yaml").is_file() and not (tmp_path / "api-standards").exists(), out


def test_a_common_yaml_of_its_own_does_not_make_a_service_old(tmp_path):
    (tmp_path / "api").mkdir()
    (tmp_path / "api/common.yaml").write_text("openapi: 3.1.0\ninfo: {title: ours, version: '1'}\n")
    code, out = init(tmp_path, "--tenancy", "single")
    assert code == 0 and (tmp_path / "api-standards/config.yaml").is_file(), out
    assert "title: ours" in (tmp_path / "api/common.yaml").read_text()


def test_an_old_service_with_the_conventions_checked_out_in_the_folder_can_run_init_again(tmp_path):
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\nstandards_version: v1.10.0\ntenancy: single\n")
    (tmp_path / "api-standards").mkdir()
    (tmp_path / "api-standards" / "VERSION").write_text("v1.0.0\n")
    code, out = init(tmp_path)
    assert code == 0, out


def test_custom_paths_are_owned_as_github_reads_them(tmp_path):
    init(tmp_path, "--tenancy", "single")
    config = tmp_path / "api-standards/config.yaml"
    config.write_text(config.read_text() + "\npaths:\n  waivers: ./book/waivers.yaml\n")
    ref = "v" + (SCRIPTS.parent / "VERSION").read_text().strip().lstrip("v")
    subprocess.run([sys.executable, str(SCRIPTS / "sync_copies.py"), "--write", "--repo", REPO, "--ref", ref,
                    "--root", str(tmp_path)], check=True, capture_output=True)
    owners = sync_copies.patterns((tmp_path / ".github/CODEOWNERS").read_text())
    assert "/book/waivers.yaml" in owners and not [p for p in owners if "/./" in p], owners


def test_trend_with_two_configs_cannot_tell(tmp_path):
    init(tmp_path, "--tenancy", "single")
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\n")
    (tmp_path / "api-standards.config.yaml").unlink()
    report = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), "--root", str(tmp_path), "--stage", "copies",
                             "--format", "json"], capture_output=True, text=True).stdout
    (tmp_path / "report.json").write_text(report)
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\n")
    p = subprocess.run([sys.executable, str(SCRIPTS / "trend.py"), "--root", str(tmp_path), "--report", "report.json"],
                       capture_output=True, text=True)
    assert p.returncode == 2 and "Traceback" not in p.stderr, p.stdout + p.stderr


def test_the_config_tool_reads_the_config_of_the_folder(tmp_path):
    init(tmp_path, "--tenancy", "single")
    p = subprocess.run([sys.executable, str(SCRIPTS / "project_config.py")], cwd=tmp_path, capture_output=True, text=True)
    assert p.returncode == 0 and "single" in p.stdout and "not found" not in p.stdout, p.stdout + p.stderr
