#!/usr/bin/env python3
"""Set up a service repo to use api-standards, in one command.

Run from the service repo root (or pass --root):

    python3 <api-standards>/scripts/init.py --tenancy multi
    python3 <api-standards>/scripts/init.py --tenancy single --ci

What it does, skipping anything that already exists (so it is safe to run again):

  1. api-standards.config.yaml   standards_version = this checkout's VERSION, standards_repo, tenancy
  2. errors/catalog.yaml         an empty catalog for the service's own business error codes
  3. managed copies              api/common.yaml, AGENTS.md, PR template, CODEOWNERS (scripts/sync_copies.py --write)
  4. CLAUDE.md                   `@AGENTS.md` and a pointer to the api-workflow skill, between markers
  5. .gitignore                  findings/ and .api-standards/ (check output and the report), added if missing
  6. with --ci                   .github/workflows/api-standards.yml from docs/service-ci.example.yml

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
import route_recipes  # noqa: E402

BEGIN = "<!-- api-standards-setup:begin -->"
END = "<!-- api-standards-setup:end -->"
REPO_RE = re.compile(r"github\.com[/:]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")

CONFIG = """\
# api-standards project configuration. Reference: docs/api-standards.config.example.yaml in api-standards.
# It describes the project; it cannot turn rules off. A Group 2 deviation needs a waiver in standards/waivers.yaml.
# Protect this file with CODEOWNERS.
version: 2

# The api-standards version this service uses. check.py exits 2 when the checkout differs.
standards_version: {version}
standards_repo: {repo}

# The OpenAPI spec files, written before the code (GEN-001).
specs:
  - name: api
    path: {spec}

# multi: every business table has tenant_id (REL-002) and tenant_id comes only from the session.
# single: the project serves one organization.
tenancy: {tenancy}

# HDR-003: the session cookie is __Host-<session_cookie_name>. Lowercase snake_case, default: session.
session_cookie_name: session

# Resource nouns that do not end in "s" (uncountable or singleton). Add one only when it really is the resource name.
plural_allowlist: []
"""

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
Do not edit api/common.yaml, the managed blocks, or api-standards.config.yaml to make a check pass.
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


def update_claude_md(root: Path, version: str, done: list) -> None:
    path = root / "CLAUDE.md"
    block = CLAUDE_BLOCK.format(begin=BEGIN, end=END, version=version)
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


IGNORED = ("findings/", ".api-standards/")


def update_gitignore(root: Path, done: list) -> None:
    """The checks write findings/ and the report into the repo; neither belongs in version control."""
    path = root / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    have = {line.strip().rstrip("/") for line in text.splitlines()}
    add = [i for i in IGNORED if i.rstrip("/") not in have]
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
    ap.add_argument("--spec", default="api/openapi.yaml", help="path of the OpenAPI spec (default: api/openapi.yaml)")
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
    config = root / "api-standards.config.yaml"
    if not config.exists() and not args.tenancy:
        print("init: --tenancy multi|single is required (multi: every table has tenant_id; single: one organization)",
              file=sys.stderr)
        return 2

    done: list[str] = []
    skipped: list[str] = []
    write_new(config, CONFIG.format(version=version, repo=repo, tenancy=args.tenancy, spec=args.spec),
              done, skipped, root)
    write_new(root / "errors" / "catalog.yaml", CATALOG, done, skipped, root)

    sync = subprocess.run([sys.executable, str(STANDARDS / "scripts" / "sync_copies.py"), "--write",
                           "--repo", repo, "--ref", version, "--root", str(root)],
                          capture_output=True, text=True)
    if sync.returncode != 0:
        print(sync.stdout + sync.stderr, file=sys.stderr)
        print("init: sync_copies.py failed", file=sys.stderr)
        return 2
    done += [line.replace(f"{root}/", "") for line in sync.stdout.splitlines()
             if line and not line.startswith("sync_copies:")]

    update_claude_md(root, version, done)
    update_gitignore(root, done)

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
    owner = repo.split("/")[0]
    print(f"\napi-standards {version} is set up in {root}. Still to do by hand:")
    print(f"  - .github/CODEOWNERS: replace @{owner}/backend-leads and @{owner}/client-reps with real people or teams")
    print(f"  - errors/catalog.yaml: add this service's business error codes when you define them")
    print(f"  - generate {args.spec} from the ontology, or write it by hand first; commit on the base branch (the full check compares with it), "
          f"then run: python3 {STANDARDS / 'scripts' / 'local_check.py'}")
    if not (root / "src").is_dir():
        print("  - .github/CODEOWNERS: this repo has no src/, so the template's code areas were left out; add a line "
              "with the backend leads for your auth, repository, transaction and audit code")
    for line in route_recipes.advice(root):
        print(f"  - {line}")
    print("  - api-standards.config.yaml: set service.error_codes_command (prints the error codes your code returns); "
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
