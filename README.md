# api-standards

REST API conventions, and the tools that check them, so that **every API written by AI follows the conventions**.

The thing that matters is the API a client really calls, not the documents or the steps that led to it. A feature of this repo is worth having if it lowers the number of convention violations in AI-written APIs. The design notes, the current state and the next steps are in [docs/purpose.md](docs/purpose.md) (in Vietnamese); this README is the user guide.

Version: see [VERSION](VERSION) (currently `v1.3.0`).

## How it works

Three layers, each with a different strength:

| Layer | What it is | What it is good for |
|---|---|---|
| **Rules** | [docs/rules.md](docs/rules.md): 56 rules in 10 chapters, each with `Scan: CI`, `AI` or `CI + AI`. [AGENTS.md](AGENTS.md) is the short summary for agents and [CLAUDE.md](CLAUDE.md) the required workflow for Claude Code | Telling an AI how to write the API correctly from the start |
| **Machine check** | `scripts/check.py` (the gate) and `scripts/local_check.py` (one command on a developer machine): 43 rules checked on the **OpenAPI spec** with Spectral, plus error codes, migrations, exceptions and managed copies | A repeatable pass/fail that is the same locally and in CI |
| **AI review** | An agent reads the code and grades it against `rules.md` (the 30 rules marked `AI` or `CI + AI`, plus "Rules without a code": tenant, authorization, sensitive data) | Everything the machine cannot see: handlers, transactions, audit, authorization |

A passing machine check is **not** a claim that the API is compliant. It reads the spec only. It does not read the handler code, call the running API, run the project's tests or compare the code with the spec. A server that accepts an array where the spec documents an object still passes. See [Not checked automatically](#not-checked-automatically).

### Rule groups

Set in [rules/registry.yaml](rules/registry.yaml), the only place a group is defined.

| Group | Meaning | Rules |
|---|---|---|
| 1 | Invariants: always blocking, no exception | 40 |
| 2 | Blocking unless an approved exception is recorded | 11 |
| 3 | Recommendations: printed, never blocking | 5 |

Chapters: `GEN` general, `URL` URLs, `MTH` methods, `STS` status codes, `RES` request and response structure, `DAT` data formats, `ERR` errors, `COL` pagination, filtering and sorting, `HDR` headers and session, `REL` reliability (transactions, audit, soft delete, jobs, timeouts). The registry also holds two engine codes: `ENG-001` (a check tool failed, fail-closed) and `ENG-003` (a managed copy drifted).

## Contents

| Path | What it holds |
|---|---|
| `CLAUDE.md`, `AGENTS.md` | Required workflow for Claude Code, and the summary of the conventions for AI agents and developers |
| `docs/rules.md` | Rule text, the authoritative version. When `AGENTS.md` and `rules.md` differ, `rules.md` is right |
| `docs/purpose.md` | The one design document: purpose, current state, known problems, next steps |
| `docs/*.example*`, `docs/pull_request_template.md`, `docs/CODEOWNERS.example` | Templates for a service repo: config, exception register, error catalog, CI file, PR checklist, CODEOWNERS |
| `rules/registry.yaml` | Group, policy and Spectral result ids of each rule |
| `rules/fixes.yaml` | How to fix each rule, shown next to a violation in the report |
| `schemas/v1/common.yaml` | Shared schemas (`Id`, `Timestamp`, `Date`, `Money`, `Pagination`, `CursorPagination`, `Error`, `Job`, ...) |
| `errors/catalog.yaml` | Shared error codes (`INVALID_REQUEST`, `NOT_FOUND`, `FORBIDDEN`, ...) |
| `examples/` | `orders.openapi.yaml` (compliant), `bad.openapi.yaml` (deliberately broken, used as the canary), `bad.expected-rules.txt`, `probe_example.py` |
| `spectral/` | The Spectral ruleset (`rules.mjs`, `functions/`), the OpenAPI structure ruleset, and `test/rules.test.mjs` |
| `scripts/` | The checking tools and their tests (see [Commands](#commands)) |
| `skills/`, `.claude-plugin/` | The four Claude Code skills, plugin and marketplace manifests |
| `.github/workflows/` | `api-checks.yml` (reusable CI for a service) and `self-test.yml` (tests of this repo) |
| `VERSION`, `tools.lock` | The release version, and the pinned tool versions with checksums |

## Install as a Claude Code plugin (recommended)

The repo is also a Claude Code plugin and marketplace. Install it once; it works in every repo and needs no clone:

```bash
claude plugin marketplace add Barry0501/api-standards
```

```bash
claude plugin install api-standards@api-standards
```

The repo is private, so Claude Code uses the git login already on the machine (for example `gh auth login` and `gh auth setup-git`). Then, in a service repo:

| Skill | What it does |
|---|---|
| `/api-standards:setup` | One-time setup of the repo (runs `scripts/init.py`): config, error catalog, shared schema, `AGENTS.md`, PR template, CODEOWNERS, and a block in `CLAUDE.md` |
| `api-standards:api-workflow` | Starts by itself whenever Claude writes or changes an API: read the rules, spec first, run the checks, hand review, report |
| `/api-standards:check` | Runs `scripts/local_check.py` and reports the result without calling an incomplete run a pass |
| `/api-standards:runtime-report` | Runs a probe against a running local copy of the API and builds an HTML report: an overview, then one page per module. English unless you ask for `--lang vi` |

Update with `claude plugin marketplace update api-standards`, then `claude plugin update api-standards@api-standards`. Keep `version` in `.claude-plugin/plugin.json` equal to `VERSION` (a test enforces it); Claude Code offers updates only when that number changes.

Without the plugin, run the setup yourself from a clone: `python3 <clone>/scripts/init.py --tenancy multi|single [--ci]`.

## Quick start in a service repo

1. **Set up once.** `/api-standards:setup`, or `python3 <clone>/scripts/init.py --tenancy multi|single [--ci]`. It creates `api-standards.config.yaml`, `errors/catalog.yaml`, the managed copies (`api/common.yaml`, `AGENTS.md`, PR template, CODEOWNERS), a `@AGENTS.md` block in `CLAUDE.md`, and adds `findings/` and `.api-standards/` to `.gitignore`. It never overwrites a file it did not create. Replace the placeholder owners in `.github/CODEOWNERS`.
2. **Write or change the API.** Read all of `docs/rules.md`. Take shared schemas by `$ref` from `api/common.yaml`; do not redefine them. Business error codes go in `errors/catalog.yaml`, each starting with the resource name.
3. **Run the check** until it exits 0: `python3 <clone>/scripts/local_check.py`. Exit 2 (`INCOMPLETE`) means a step could not run; it is never a pass.
4. **Review by hand** what the machine does not check: every rule marked `AI` or `CI + AI`, the `CI` rules the command does not cover, and "Rules without a code". The report lists them.
5. **Commit on the base branch first.** The full check compares error codes with `base_branch` (ERR-003), so the repo needs at least one commit there.

## Commands

All scripts need python3. The checks also need node, npm and git. Tools are pinned in `tools.lock` and installed on first use into `~/.cache/api-standards/<VERSION>-<hash>/` (a Python venv with PyYAML via `pip --require-hashes`, and Spectral via `npm ci`); `API_STANDARDS_CACHE` changes the folder. Nothing is taken from the machine's own packages.

| Command | Purpose |
|---|---|
| `scripts/check.py` | The gate. Runs stages, writes `findings/<stage>.jsonl`, prints the verdict. `--spec [NAME=]PATH` (repeatable) and `--stage spec\|copies\|catalog` for a quick, partial check; `--format json` for agents and CI; `--emit-only` to write findings without a verdict |
| `scripts/local_check.py` | What a developer runs: `check.py` + error codes + migrations, then writes the report. `--spec` for one file, `--report-dir`, `--no-report` |
| `scripts/gate.py` | The verdict over every `findings/*.jsonl`: Group 1 fails, Group 2 fails unless an approved, unexpired exception matches, Group 3 is printed. Run by `check.py`; can be run alone after `check.py --emit-only` |
| `scripts/init.py` | One-command setup of a service repo (see Quick start) |
| `scripts/sync_copies.py` | `--write` creates or updates the managed copies, `--check` fails if one drifted from the version in use |
| `scripts/check_error_codes.py`, `scripts/check_migrations.py` | ERR-002 / ERR-003 (error codes against the catalog) and REL-002 (audit columns in SQL migrations) |
| `scripts/project_config.py` | Validates the config and can emit the Spectral ruleset for it |
| `scripts/resolve_spec.py` | Resolves `$ref` in a spec and prints JSON |
| `scripts/toolchain.py` | `install` or `paths` for the pinned tools |

Exit code, for `check.py`, `gate.py` and `local_check.py`: **0** pass, **1** violations, **2** the check could not run (bad config, version mismatch, tool failure, base branch not found). Exit 2 is never a pass.

Stages of `check.py`, each writing its own findings file:

| Stage | Checks |
|---|---|
| `base.preflight` | Every configured spec exists and is OpenAPI YAML (GEN-001) |
| `base.spec` | Spectral: OpenAPI structure and the conventions ruleset, per spec; then the **canary**: `examples/bad.openapi.yaml` must fail with exactly the rule codes in `examples/bad.expected-rules.txt`, otherwise the chain is broken (`ENG-001`) |
| `base.copies` | Managed copies are in step with the version in use: shared schema, `AGENTS.md`, PR template, CODEOWNERS (GEN-002, ENG-003) |
| `base.catalog` | Error codes from the specs (and from `service.error_codes_command`, if set) against the shared and the service catalog, and against the catalog at the merge base with `base_branch` (ERR-002, ERR-003) |

A tool failure becomes a finding `ENG-001` and fails the run: there is no `|| true` and no "empty output means pass".

## Configuration

`api-standards.config.yaml` at the service root holds every input of the checks, so a local run and CI use the same settings (template: [docs/api-standards.config.example.yaml](docs/api-standards.config.example.yaml)). It describes the project; it cannot turn rules off or relax them. Unknown keys fail the check.

| Key | Meaning |
|---|---|
| `version` | `2` (version 1, with only `tenancy`, `plural_allowlist` and `session_cookie_name`, is still read) |
| `standards_version`, `standards_repo` | The api-standards tag the service uses (must equal this checkout's `VERSION`, else exit 2) and its `owner/name` |
| `specs` | One or more `{name, path}`; the name prefixes targets in the exception register. Default `api` = `api/openapi.yaml` |
| `paths` | `common_schema` (`api/common.yaml`), `catalog` (`errors/catalog.yaml`), `exceptions` (`api/exceptions.yaml`), `waivers` (framework tier only) |
| `base_branch` | Branch for the released-error-codes comparison (default `main`) |
| `required_stages` | Extra stages the gate must see findings for |
| `tenancy` | `multi` (default: `tenant_id` required on every business table) or `single` |
| `session_cookie_name` | HDR-003: the cookie is `__Host-<name>`; default `session` |
| `plural_allowlist` | Resource nouns that do not end in "s", `me` and `settings` included: there is no shared list. Add a word only when it really is the resource name |
| `service` | Optional `error_codes_command` (prints `[{"code", "location"}]`), `routes_command`, `infra_routes` |

### Exceptions (Group 2)

A Group 2 finding passes only with an entry in `api/exceptions.yaml` (template: [docs/exceptions.example.yaml](docs/exceptions.example.yaml)) with `id`, `rule`, `target`, `reason`, `risk`, `plan`, `approved_by` and `review_date`. The `target` is `<spec name>:<path in the spec>` (for example `api:paths./tenant-settings.put`), matched as a prefix on whole segments. An entry past its `review_date` fails again. Group 1 has no exceptions. CODEOWNERS makes a backend lead approve every change to the register. **An AI does not add exceptions: it asks the user.**

## The report

`local_check.py` writes `.api-standards/report.html` (one self-contained page, opens in any browser) and `.api-standards/report.json` (the same content for tools and AI agents). It holds the result, a short **To do** list, every violation grouped by rule with **how to fix it** (hints in `rules/fixes.yaml`; a fix that is a team's decision is flagged), paths relative to the repo so the file can be shared, what was **not** checked, and a checklist of what must still be reviewed by hand. The report never changes the exit code.

## Runtime probe and report

The spec check cannot see the running API. For that there is a separate, human-facing view:

- `scripts/probe_lib.py` records requests and responses and applies the checks that hold for any response (status, headers, envelope, error shape, formats).
- `examples/probe_example.py` is a worked example for one service; copy it and change the scenarios for another.
- `scripts/runtime_report.py --probe probe-result.json --spec <spec>` builds one HTML page: an overview, then one page per module. English by default, `--lang vi` for Vietnamese.

Run a probe only against a **local, disposable** instance with test data: it sends invalid and hostile requests on purpose. The report is not a gate. It was tried on one backend so far.

## CI (hard gate)

| File | Role |
|---|---|
| `.github/workflows/api-checks.yml` | Reusable workflow that a service repo calls (template: [docs/service-ci.example.yml](docs/service-ci.example.yml)) |
| `.github/workflows/self-test.yml` | Tests this project itself |

The workflow has two jobs and runs the same commands as a developer machine, so CI and a local run give the same verdict:

| Job | Runs | Covers |
|---|---|---|
| `contract` | `scripts/check.py --config <config_path>` | GEN-001, GEN-002, Spectral rules, managed copies, error codes (ERR-002, ERR-003 against the base branch), Group 2 exceptions |
| `migrations` | `scripts/check_migrations.py` | REL-002 |

Its inputs are `standards_repo`, `standards_ref` (must equal `standards_version` in the config), `config_path` and `migrations_dir`. The specs, paths and base branch come from `api-standards.config.yaml`, not from the workflow. Exit 1 (violations) and exit 2 (the check could not run) both fail the job.

CI blocks merges only when the jobs are set as **required checks** in branch protection (applied to admins too). The workflows have not run on GitHub with the current version yet.

## Versioning and release

- `VERSION` is the release version. `.claude-plugin/plugin.json` `version` must equal it, and the release tag `vX.Y.Z` must equal it (tests enforce both).
- A service pins the version in `standards_version`, and its CI checks out api-standards at the same tag. Bump it together with `sync_copies.py --write`.
- Released error codes are never removed and never change meaning (ERR-003).

## Run the tool's own tests

```bash
node --test spectral/test/rules.test.mjs
```

```bash
python3 -m pytest scripts/ -q
```

The Python tests need `pytest` and `pyyaml`. One test checks the release tag and is skipped unless `HEAD` has a `v*` tag (or `RELEASE_TAG` is set).

## Not checked automatically

- Rules marked `Scan: AI`.
- Handler code and the running API: nothing in the gate compares them with the spec. The runtime probe helps a person, but it is not a gate and does not read code.
- The service's own tests: run them in the service's CI.
- Runtime behaviour: cookie attributes, the `Origin` check, transactions, auditing, per-object authorization, tenant isolation, sensitive data.
- Rule `RES-006` (a request body of the wrong JSON type returns `400`): only AI review checks it, and how reliably is not measured yet.

## Status and next steps

The chosen direction is that an AI reads the code and grades it against `rules.md` in three steps (list the endpoints, grade each group, report), with the spec checker kept as it is. How much this lowers violations has not been measured; that is the next step. Known open item: several documents and 12 rules still describe a "spec first" order of work, to be settled after the measurement. Details: [docs/purpose.md](docs/purpose.md).
