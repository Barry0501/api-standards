#!/usr/bin/env python3
"""Set up a service repo to use api-standards, in one command.

Run from the service repo root (or pass --root):

    python3 <api-standards>/scripts/init.py --tenancy multi
    python3 <api-standards>/scripts/init.py --tenancy single --ci

What it does, skipping anything that already exists (so it is safe to run again):

  1. api-standards/config.yaml   standards_version = this checkout's VERSION, standards_repo, tenancy
  2. api-standards/errors.yaml   an empty catalog for the service's own business error codes
  3. managed copies              api-standards/common.yaml, AGENTS.md, PR template, CODEOWNERS (sync_copies.py --write)
  4. CLAUDE.md                   `@AGENTS.md` and a pointer to the api-workflow skill, between markers
  5. .gitignore                  findings/ and api-standards/out/ (check output and the report), added if missing
  6. with --ci                   .github/workflows/api-standards.yml from docs/service-ci.example.yml

A service set up before the api-standards/ folder, with or without a config file, keeps its places.
It never overwrites a file it did not create, and it prints what is left for a person to do.
The repository (owner/name) comes from --repo, else `repository` in .claude-plugin/plugin.json,
else the git remote of this checkout.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

STANDARDS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)   # PyYAML comes from tools.lock, not from the machine

import project_config  # noqa: E402
import route_recipes  # noqa: E402
import sync_copies  # noqa: E402

BEGIN = "<!-- api-standards-setup:begin -->"
END = "<!-- api-standards-setup:end -->"
REPO_RE = re.compile(r"github\.com[/:]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")

CONFIG = """\
# api-standards project configuration. Reference: docs/api-standards.config.example.yaml in api-standards.
# It describes the project; it cannot turn rules off. A Group 2 deviation needs a waiver in {waivers}.
# Protect this file with CODEOWNERS.
version: 2

# The api-standards version this service uses. check.py exits 2 when the checkout differs.
standards_version: {version}
standards_repo: {repo}

# The OpenAPI spec files, written before the code (GEN-001).
specs:
{specs}

# multi: every business table has tenant_id (REL-002) and tenant_id comes only from the session.
# single: the project serves one organization.
tenancy: {tenancy}

# HDR-003: the session cookie is __Host-<session_cookie_name>. Lowercase snake_case, default: session.
session_cookie_name: session

# Resource nouns that do not end in "s" (uncountable or singleton). Add one only when it really is the resource name.
plural_allowlist: {plural}
{service}"""

CATALOG = """\
# This service's business error codes (ERR-002): UPPER_SNAKE_CASE, each starting with the resource name.
# The shared codes (INVALID_REQUEST, NOT_FOUND, ...) are read from api-standards: do not copy them here.
# ERR-003: a released code is never removed and never changes its HTTP status; to retire one set deprecated: true.
# Example:  ORDER_ALREADY_SHIPPED: { http: 409, meaning: "Order has been handed to the carrier and cannot be cancelled" }
codes: {}
"""

CLAUDE_BLOCK = """\
{begin}
## API conventions (api-standards {version})

For any task that writes or changes a REST API (endpoint, OpenAPI spec, error code, response or request shape),
use the `api-workflow` skill of the api-standards plugin. It reads the rules, has you change the ontology (or, for
an API not generated from it, write the spec first), runs the checks and has a separate agent review the code.
Do not edit {common}, the managed blocks, or {config} to make a check pass.
{end}
"""


def repo_from_url(url: str) -> str | None:
    m = REPO_RE.search(url.strip())
    return f"{m.group(1)}/{m.group(2)}" if m else None


def detect_repo() -> str | None:
    manifest = STANDARDS / ".claude-plugin" / "plugin.json"
    if manifest.exists():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except ValueError:
            data = {}
        repo = data.get("repository")
        if isinstance(repo, dict):
            repo = repo.get("url")
        if isinstance(repo, str) and repo_from_url(repo):
            return repo_from_url(repo)
    try:
        url = subprocess.run(["git", "-C", str(STANDARDS), "remote", "get-url", "origin"],
                             capture_output=True, text=True, check=True).stdout
        return repo_from_url(url)
    except (OSError, subprocess.CalledProcessError):
        return None


def write_new(path: Path, text: str, done: list, skipped: list, root: Path) -> None:
    rel = path.relative_to(root)
    if path.exists():
        skipped.append(f"{rel} already exists, left as it is")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    done.append(f"created {rel}")


def onboarding(root: Path) -> tuple[dict, str | None]:
    """What `onboard.py` found and the owner answered; ({}, None) for a service that did not use it. It runs as a
    command because it needs the toolchain's YAML."""
    used = [root / project_config.onboard_dir(root) / "inventory.json", root / project_config.answers_path(root)]
    if not any(p.exists() for p in used):
        return {}, None
    p = subprocess.run([sys.executable, str(STANDARDS / "scripts" / "onboard.py"), "gate", "--root", str(root)],
                       capture_output=True, text=True)
    try:
        return json.loads(p.stdout), None if p.returncode == 0 else p.stderr
    except json.JSONDecodeError:
        return {}, p.stdout + p.stderr


def scalar(value: str) -> str:
    """Plain where YAML reads it back as the same string, else quoted."""
    plain = re.fullmatch(r"[A-Za-z_./][\w./-]*", value) and value.lower() not in ("true", "false", "null", "yes", "no",
                                                                                 "on", "off")
    return value if plain else json.dumps(value)


def spec_entries(paths: list[str]) -> str:
    """The `specs:` list, with a name the config accepts for every file; a file name may hold anything."""
    names: list[str] = []
    for path in paths:
        stem = Path(path).name.lstrip(".").split(".")[0].lower()
        name = "api" if len(paths) == 1 else re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
        if not re.match(r"[a-z]", name) or name in ("src", "catalog"):
            name = f"spec-{name}".rstrip("-")
        while name in names:
            name += "-2"
        names.append(name)
    return "\n".join(f"  - name: {scalar(n)}\n    path: {scalar(p)}" for n, p in zip(names, paths))


def service_block(found: dict, answers: str) -> str:
    lines = [f"  {key}: {json.dumps(found[key])}" for key in ("routes_command", "error_codes_command", "infra_routes")
             if found.get(key)]
    return f"\n# Declared during onboarding ({answers}).\nservice:\n" + "\n".join(lines) + "\n" \
        if lines else ""


def update_claude_md(root: Path, version: str, done: list, paths: dict, config: str) -> None:
    path = root / "CLAUDE.md"
    block = CLAUDE_BLOCK.format(begin=BEGIN, end=END, version=version, common=paths["common_schema"], config=config)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if BEGIN in text and END in text:
        head, rest = text.split(BEGIN, 1)
        new = head + block.rstrip("\n") + rest.split(END, 1)[1]
        if new != text:
            path.write_text(new, encoding="utf-8")
            done.append("updated the api-standards block in CLAUDE.md")
        return
    parts = []
    if text.strip():
        parts.append(text.rstrip("\n") + "\n")
    # sync_copies puts the guide into CLAUDE.md itself when there is no AGENTS.md; import it only when it exists.
    if (root / "AGENTS.md").exists() and "@AGENTS.md" not in text:
        parts.append("@AGENTS.md\n")
    parts.append(block)
    path.write_text("\n".join(parts), encoding="utf-8")
    done.append("updated CLAUDE.md" if text.strip() else "created CLAUDE.md")


def update_gitignore(root: Path, done: list, ignored: tuple) -> None:
    """The checks write their findings and the report into the repo; neither belongs in version control."""
    path = root / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    have = {line.strip().rstrip("/") for line in text.splitlines()}
    add = [i for i in ignored if i.rstrip("/") not in have]
    if not add:
        return
    head = text if not text or text.endswith("\n") else text + "\n"
    path.write_text(head + ("\n" if head else "") + "# api-standards: check output and report\n" + "\n".join(add) + "\n",
                    encoding="utf-8")
    done.append(("updated" if text else "created") + " .gitignore")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--repo", help="the api-standards repository, owner/name (default: detected)")
    ap.add_argument("--tenancy", choices=("multi", "single"), help="required when the config is created")
    ap.add_argument("--spec", help="path of the OpenAPI spec (default: what onboarding recorded, else api/openapi.yaml)")
    ap.add_argument("--ci", action="store_true", help="also create .github/workflows/api-standards.yml")
    args = ap.parse_args()

    root = args.root.resolve()
    if not root.is_dir():
        print(f"init: {root} is not a directory", file=sys.stderr)
        return 2
    version = (STANDARDS / "VERSION").read_text(encoding="utf-8").strip()
    repo = args.repo or detect_repo()
    if not repo or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        print("init: cannot tell the api-standards repository; pass --repo owner/name", file=sys.stderr)
        return 2
    found, broken = onboarding(root)
    if broken:
        print(f"init: the onboarding of this service cannot be read:\n{broken}", file=sys.stderr)
        return 2
    if found.get("blocked"):
        print("init: nothing written, onboarding is not finished:\n  " + "\n  ".join(found["blocked"])
              + f"\nRun: python3 {STANDARDS / 'scripts' / 'onboard.py'} questions --root {root}", file=sys.stderr)
        return 2
    if args.tenancy and found.get("tenancy") and args.tenancy != found["tenancy"]:
        print(f"init: --tenancy {args.tenancy} contradicts the recorded answer `{found['tenancy']}`: nothing written; "
              "change the answer (onboard.py questions --all, then answer) if it is wrong", file=sys.stderr)
        return 2
    if args.ci and found.get("ci_allowed") is False:
        print("init: the recorded answer is a trial with reports only, so --ci is refused: nothing written",
              file=sys.stderr)
        return 2
    args.tenancy = args.tenancy or found.get("tenancy")
    specs = [args.spec] if args.spec else found.get("specs") or ["api/openapi.yaml"]
    if not project_config.is_legacy(root) and (root / project_config.FOLDER / "VERSION").is_file():
        print(f"init: {project_config.FOLDER}/ holds a checkout of the conventions: move it, the service keeps its own "
              "files there; nothing written", file=sys.stderr)
        return 2
    # A service set up before the folder keeps its places; a new one gets the folder.
    try:
        config = project_config.config_path(root)
    except project_config.ConfigError as e:
        print(f"init: {e}; nothing written", file=sys.stderr)
        return 2
    folder = not project_config.is_legacy(root)
    if folder:
        config = root / project_config.FOLDER_CONFIG
    paths = project_config.default_paths(config)
    if not config.exists() and not args.tenancy:
        print("init: --tenancy multi|single is required (multi: every table has tenant_id; single: one organization)",
              file=sys.stderr)
        return 2

    done: list[str] = []
    skipped: list[str] = []
    write_new(config, CONFIG.format(version=version, repo=repo, tenancy=args.tenancy, specs=spec_entries(specs),
                                    plural=json.dumps(found.get("plural_allowlist") or []), service=service_block(found, project_config.answers_path(root).as_posix()),
                                    waivers=paths["waivers"]),
              done, skipped, root)
    write_new(root / paths["catalog"], CATALOG, done, skipped, root)

    sync = subprocess.run([sys.executable, str(STANDARDS / "scripts" / "sync_copies.py"), "--write",
                           "--repo", repo, "--ref", version, "--root", str(root)],
                          capture_output=True, text=True)
    if sync.returncode != 0:
        print(sync.stdout + sync.stderr, file=sys.stderr)
        print("init: sync_copies.py failed", file=sys.stderr)
        return 2
    done += [line.replace(f"{root}/", "") for line in sync.stdout.splitlines()
             if line and not line.startswith("sync_copies:")]

    update_claude_md(root, version, done, paths, str(config.relative_to(root)))
    update_gitignore(root, done, ("findings/", f"{project_config.FOLDER}/out/" if folder else ".api-standards/"))

    if args.ci:
        template = (STANDARDS / "docs" / "service-ci.example.yml").read_text(encoding="utf-8")
        template = template.replace("my-org/api-standards", repo)
        template = re.sub(r"@v\d+\.\d+\.\d+", f"@{version}", template)
        template = re.sub(r"standards_ref: v\d+\.\d+\.\d+", f"standards_ref: {version}", template)
        write_new(root / ".github" / "workflows" / "api-standards.yml", template, done, skipped, root)

    for line in done:
        print(f"  + {line}")
    for line in skipped:
        print(f"  = {line}")
    owner = sync_copies.service_owner(root) or "my-org"
    print(f"\napi-standards {version} is set up in {root}. Still to do by hand:")
    print(f"  - .github/CODEOWNERS: replace @{owner}/backend-leads and @{owner}/client-reps with real people or teams")
    print(f"  - {paths['catalog']}: add this service's business error codes when you define them")
    print(f"  - generate {specs[0]} from the ontology, or write it by hand first; commit on the base branch (the full check compares with it), "
          f"then run: python3 {STANDARDS / 'scripts' / 'local_check.py'}")
    if not (root / "src").is_dir():
        print("  - .github/CODEOWNERS: this repo has no src/, so the template's code areas were left out; add a line "
              "with the backend leads for your auth, repository, transaction and audit code")
    for line in route_recipes.advice(root):
        print(f"  - {line}")
    print(f"  - {config.relative_to(root)}: set service.error_codes_command (prints the error codes your code returns); "
          "without it and without routes_command, ERR-002 and route coverage are left to the independent review")
    tables = [f for f in (root / "migrations").glob("*.sql")] if (root / "migrations").is_dir() else []
    if tables:
        print(f"  - migrations/ already has {len(tables)} SQL file(s): on an existing service expect the first run to "
              "fail (REL-002 on tables without the audit columns, spec rules on an older spec). See the README, "
              "'Adopting on an existing service'")
    if args.ci:
        print("  - CI: add the secret API_STANDARDS_TOKEN used by .github/workflows/api-standards.yml; "
              "make the jobs required checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
