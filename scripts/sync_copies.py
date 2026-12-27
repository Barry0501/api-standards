#!/usr/bin/env python3
"""Keep the files a service copies from api-standards in step with the version its CI uses.

    # In CI (fails when a copy has drifted from api-standards at --ref)
    python3 <api-standards>/scripts/sync_copies.py --check --repo my-org/api-standards --ref v1.1.0
    # In the service repo, to create or update the copies after adopting or bumping the version
    python3 <api-standards>/scripts/sync_copies.py --write --repo my-org/api-standards --ref v1.1.0

Run it from the service repo root (or pass --root). <api-standards> must be a checkout of --ref.

| Copy in the service | Source in api-standards | How it is kept in step |
|---|---|---|
| api-standards/common.yaml | schemas/v1/common.yaml | identical (GEN-002) |
| AGENTS.md (or CLAUDE.md) | AGENTS.md | managed block: identical between the begin/end markers; anything outside is the project's own |
| .github/pull_request_template.md | docs/pull_request_template.md | managed block, links point to --repo at --ref |
| .github/CODEOWNERS | docs/CODEOWNERS.example | every protected path, every spec and every project rule file in the config, is listed with an owner; owners are the project's own |

The shared error codes are not copied at all: check_error_codes.py reads them from api-standards.
"""
import argparse
import posixpath
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)   # PyYAML comes from tools.lock, not from the machine

STANDARDS = Path(__file__).resolve().parent.parent
BEGIN = re.compile(r"^<!-- api-standards:begin ref=(\S+) .*-->$", re.M)
END = "<!-- api-standards:end -->"
TEMPLATE_REPO = "my-org/api-standards"
TEMPLATE_REF = "v1.0.0"


def service_owner(root) -> str | None:
    """The account or organisation of the service's own origin remote: its teams own its files."""
    try:
        p = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True,
                           timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"github\.com[:/]([A-Za-z0-9_.-]+)/[^/]+$", p.stdout.strip()) if p.returncode == 0 else None
    return m.group(1) if m else None


def render(text: str, repo: str, ref: str, owner: str | None = None) -> str:
    """`owner` names the teams in CODEOWNERS; without it the placeholder @my-org stays for a person to replace."""
    text = text.replace(f"github.com/{TEMPLATE_REPO}/blob/{TEMPLATE_REF}/", f"github.com/{repo}/blob/{ref}/")
    text = text.replace(TEMPLATE_REPO, repo)
    return text.replace("@my-org/", f"@{owner}/") if owner else text


def norm(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").strip("\n").split("\n"))


def begin_marker(ref: str) -> str:
    return (f"<!-- api-standards:begin ref={ref} · managed by api-standards (scripts/sync_copies.py); "
            "edits inside this block fail CI, add project-specific text outside it -->")


def block(content: str, ref: str) -> str:
    return f"{begin_marker(ref)}\n{content.strip(chr(10))}\n{END}\n"


def first_existing(root: Path, candidates: list[str]) -> Path:
    for c in candidates:
        if (root / c).exists():
            return root / c
    return root / candidates[0]


# ---------- the three kinds of copy ----------

def exact(name, source: Path, target: Path, ref, write):
    want = source.read_text(encoding="utf-8")
    if target.exists() and target.read_text(encoding="utf-8") == want:
        return []
    if write:
        existed = target.exists()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(want, encoding="utf-8")
        return [f"{'updated' if existed else 'created'} {target}"]
    state = "is missing" if not target.exists() else f"differs from api-standards at {ref}"
    return [f"GEN-002: {target} {state} ({name})"]


def managed_block(name, source: Path, target: Path, repo, ref, write):
    want = render(source.read_text(encoding="utf-8"), repo, ref)
    text = target.read_text(encoding="utf-8") if target.exists() else None
    found = list(BEGIN.finditer(text)) if text is not None else []
    end = text.find(END, found[0].end()) if len(found) == 1 else -1

    if text is not None and len(found) == 1 and end != -1:
        current_ref = found[0].group(1)
        inside = text[found[0].end():end]
        if current_ref == ref and norm(inside) == norm(want):
            return []
        if not write:
            why = (f"is managed at {current_ref}, CI uses {ref}" if current_ref != ref
                   else "was edited inside the managed block")
            return [f"{target} {why} ({name})"]
        start_of_line = text.rfind("\n", 0, found[0].start()) + 1
        rest = text[end + len(END):].lstrip("\n")
        new = text[:start_of_line] + block(want, ref) + ("\n" + rest if rest else "")
        target.write_text(new, encoding="utf-8")
        return [f"updated the managed block in {target}"]

    if not write:
        if text is None:
            return [f"{target} is missing ({name})"]
        if len(found) > 1:
            return [f"{target} has {len(found)} managed blocks; keep one ({name})"]
        return [f"{target} has no api-standards:begin/end markers (an old full copy?) ({name})"]
    if text is not None and len(found) > 1:
        return [f"cannot update {target}: it has {len(found)} managed blocks; keep one, then run again"]

    target.parent.mkdir(parents=True, exist_ok=True)
    if text is None:
        target.write_text(block(want, ref), encoding="utf-8")
        return [f"created {target}"]
    kept = ("\n<!-- Project-specific part. Kept from the previous copy of this file: "
            "delete whatever repeats the managed block above. -->\n\n" + text.strip("\n") + "\n")
    target.write_text(block(want, ref) + kept, encoding="utf-8")
    return [f"added the managed block to {target}; the old content is kept below it, review it"]


def patterns(text: str) -> dict[str, list[str]]:
    out = {}
    for line in text.splitlines():
        parts = line.split("#")[0].split()
        if parts:
            out[parts[0]] = parts[1:]
    return out


CODE_AREA = "/src/"  # the template's code areas (auth, repository, transaction, audit) assume a src/ layout


def drop_code_areas(template: str) -> str:
    """For a service without src/: the template's /src/ lines would protect nothing, so they are left out, with a
    note to give owners to the service's own auth, repository, transaction and audit code instead."""
    lines = [line for line in template.splitlines() if not line.startswith(CODE_AREA)]
    out = "\n".join(lines).replace(
        "# Areas that scripts can only partially check (Group 1)",
        "# Areas that scripts can only partially check (Group 1): this repo has no src/, so add a line with the\n"
        "# backend leads for each place that holds authentication, repositories, transactions and audit (e.g. internal/...)")
    return out + "\n"


def move_template(template: str, paths: dict, config: str) -> str:
    """The CODEOWNERS template names the files of the api-standards/ folder; name the places this service uses."""
    places = {"/api-standards/waivers.yaml": paths["waivers"],
              "/api-standards/breaking-changes.yaml": paths["breaking_changes"],
              "/api-standards/errors.yaml": paths["catalog"], "/api-standards/config.yaml": config}
    for old, new in places.items():
        template = re.sub(rf"^{re.escape(old)}\s+", lambda m: f"/{new} ".ljust(len(m.group(0))), template, flags=re.M)
    return template.replace("in api-standards/config.yaml", f"in {config}")


def places_of(config: Path | None, cfg: dict | None) -> tuple[dict, str]:
    """(paths, config file) to name in CODEOWNERS: those of the folder, else those from before it."""
    import project_config

    if config is not None and project_config.default_paths(config) is project_config.FOLDER_PATHS:
        paths = cfg["paths"] if cfg else project_config.FOLDER_PATHS
        # as GitHub reads them: it does not match a pattern with ./ in it
        return {k: posixpath.normpath(v) for k, v in paths.items()}, project_config.FOLDER_CONFIG
    return project_config.V2_PATHS, project_config.DEFAULT_PATH


def protected_paths(name, source: Path, target: Path, repo, ref, write, spec_paths=(), project_paths=(), root=None,
                    places: tuple[dict, str] | None = None):
    """Every protected path of the template, plus every spec file of the service (spec_paths, repo-relative) and every
    file of its project rules (project_paths), must have an owner. The template names neither: where they are is the
    service's choice. The template's /src/ code areas apply only to a service that has src/ (root given)."""
    template = render(source.read_text(encoding="utf-8"), repo, ref, service_owner(root) if root is not None else None)
    paths, config = places or places_of(None, None)
    template = move_template(template, paths, config)
    spec_owners_from, lead_owners_from = f"/{paths['catalog']}", f"/{paths['waivers']}"
    if root is not None and not (Path(root) / CODE_AREA.strip("/")).is_dir():
        template = drop_code_areas(template)
    want = patterns(template)
    for paths, owners_from, heading in (
            (spec_paths, spec_owners_from, "The service's OpenAPI specs (`specs` in the api-standards config)"),
            (project_paths, lead_owners_from, "The service's own rules (`project_rules` in the api-standards config)")):
        owners = " ".join(want.get(owners_from) or [])
        extra = list(dict.fromkeys(f"/{p.lstrip('/')}" for p in paths if f"/{p.lstrip('/')}" not in want))
        if extra:
            template = template.rstrip("\n") + f"\n\n# {heading}\n" + "\n".join(f"{p:<33} {owners}" for p in extra) + "\n"
            want = patterns(template)
    have = patterns(target.read_text(encoding="utf-8")) if target.exists() else {}
    missing = [p for p in want if not have.get(p)]
    if not missing:
        return []
    if not write:
        return [f"{target} does not give an owner to: {', '.join(missing)} ({name})"]
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(template, encoding="utf-8")
        return [f"created {target}; check that the owner teams exist"]
    lines = [line for line in template.splitlines() if line.split("#")[0].split()[:1] and line.split()[0] in missing]
    with target.open("a", encoding="utf-8") as f:
        f.write(f"\n# Added by api-standards sync ({ref}): protected paths; check the owners\n" + "\n".join(lines) + "\n")
    return [f"added {len(lines)} protected path(s) to {target}; check the owners"]


def main() -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="fail if a copy has drifted")
    mode.add_argument("--write", action="store_true", help="create or update the copies")
    ap.add_argument("--repo", required=True, help="the api-standards repo, owner/name (for links and owner teams)")
    ap.add_argument("--ref", required=True, help="the api-standards version the service uses, e.g. v1.1.0")
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--common-schema", help="default: paths.common_schema of the config")
    ap.add_argument("--config", type=Path, help="service config, for the spec paths that need an owner "
                                                "(default: <root>/api-standards/config.yaml, else api-standards.config.yaml)")
    args = ap.parse_args()
    spec_paths, project_paths, cfg = [], [], None
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import project_config

    try:
        config = args.config or project_config.config_path(args.root)
        common = args.common_schema or project_config.default_paths(config)["common_schema"]
        if config.exists():
            cfg = project_config.load_full(config)[0]
            spec_paths = [s["path"] for s in cfg["specs"]]
            project_paths = project_config.project_files(cfg)
            common = args.common_schema or cfg["paths"]["common_schema"]
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}")
        return 1

    root = args.root
    agents = first_existing(root, ["AGENTS.md", "CLAUDE.md"])
    template = first_existing(root, [".github/pull_request_template.md", ".github/PULL_REQUEST_TEMPLATE.md",
                                     "pull_request_template.md", "docs/pull_request_template.md"])
    codeowners = first_existing(root, [".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"])

    results = []
    results += exact("shared schemas", STANDARDS / "schemas/v1/common.yaml", root / common, args.ref, args.write)
    results += managed_block("guide for AI agents and developers", STANDARDS / "AGENTS.md", agents, args.repo, args.ref, args.write)
    results += managed_block("PR checklist", STANDARDS / "docs/pull_request_template.md", template, args.repo, args.ref, args.write)
    results += protected_paths("review gate", STANDARDS / "docs/CODEOWNERS.example", codeowners, args.repo, args.ref, args.write,
                               spec_paths, project_paths, root, places_of(config, cfg))

    for r in results:
        print(r)
    if args.check and results:
        print(f"\nThese files are copies of api-standards {args.ref}. To bring them in step, run from the service repo root:\n"
              f"  python3 <api-standards checkout at {args.ref}>/scripts/sync_copies.py --write --repo {args.repo} --ref {args.ref}\n"
              "then review and commit the changes. How copies work: api-standards/docs/reference.md#managed-copies")
        return 1
    print(f"sync_copies: {'up to date' if not results else 'done'} ({args.ref})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
