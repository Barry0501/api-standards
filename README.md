# api-standards

REST API conventions and a spec checking tool, so that APIs written by AI follow the conventions.

## Contents

| Path | What it holds |
|---|---|
| `CLAUDE.md` | Required workflow for Claude Code when writing an API |
| `AGENTS.md` | Summary of the conventions for AI agents and developers |
| `docs/rules.md` | Rule text, the authoritative version |
| `rules/registry.yaml` | Group of each rule (1: blocking, 2: needs an exception, 3: recommendation) |
| `rules/fixes.yaml` | How to fix each rule, shown next to a violation in the report |
| `schemas/v1/common.yaml` | Shared schemas |
| `examples/` | A compliant sample spec and a deliberately broken one |
| `errors/catalog.yaml` | Shared error codes |
| `scripts/`, `spectral/` | Checking tools, and `scripts/init.py` for one-command repo setup |
| `.claude-plugin/`, `skills/` | Claude Code plugin and marketplace manifests, and the three skills |
| `docs/*.example*`, `docs/pull_request_template.md` | Template files for a service repo |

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

Update with `claude plugin marketplace update api-standards`, then `claude plugin update api-standards@api-standards`. Keep `version` in `.claude-plugin/plugin.json` equal to `VERSION` (a test enforces it); Claude Code offers updates only when that number changes.

Without the plugin, run the setup yourself from a clone: `python3 <clone>/scripts/init.py --tenancy multi|single [--ci]`.

## Check one spec

```bash
python3 scripts/check.py --spec <path to spec> --stage spec
```

Exit code: 0 pass, 1 violations, 2 configuration or tool error. Needs python3, node, npm and git. The first run on a new machine downloads Spectral into `~/.cache/api-standards/`.

The default session cookie name is `session`; change it with `session_cookie_name` in `api-standards.config.yaml` (template: `docs/api-standards.config.example.yaml`).

## Use in a service repo

From the service root:

```bash
python3 <path to this project>/scripts/sync_copies.py --write --repo <owner>/api-standards --ref <version>
```

The command creates `api/common.yaml`, `AGENTS.md`, the PR template and CODEOWNERS. For Claude Code, add the line `@AGENTS.md` to the service's `CLAUDE.md`.

## Run all checks locally

From the service root:

```bash
python3 <path to this project>/scripts/local_check.py
```

| Step | Runs when | Needs |
|---|---|---|
| spec | always | node, npm |
| ast-grep | there is Rust code in `src/` | `cargo install ast-grep --locked` |
| error codes | `src/` exists | |
| migrations | `migrations/` exists | |
| tests | `Cargo.toml` exists (`cargo test`) | Rust |
| contract | `--url` is given and `CONTRACT_TEST_SESSION` is set | `pip install "schemathesis>=4,<5"` |

After the steps it writes a report, `.api-standards/report.html` (one self-contained page that opens in any browser) plus `.api-standards/report.json` (the same content for tools and AI agents) (`--report-dir` changes the folder, `--no-report` skips it). It holds the result, a short **To do** list, every violation grouped by rule with **how to fix it** (hints live in `rules/fixes.yaml`; a fix that is a team's decision is flagged), paths relative to the repo so the file can be shared, what was **not** checked (steps that did not run), and a checklist of what must still be reviewed by hand: the rules marked `AI`, the "Rules without a code" and the runtime behaviour. The report never changes the exit code, and a passing report is not a claim that the API is compliant. `scripts/init.py` adds `.api-standards/` and `findings/` to `.gitignore`.

`--spec <file>` selects the spec (the spec step then checks the spec rules only). Exit code: 0 pass, 1 violations, 2 a step could not run. This command does not block merges; that is CI's job.

## CI (hard gate)

| File | Role |
|---|---|
| `.github/workflows/api-checks.yml` | Reusable workflow that a service repo calls (template: `docs/service-ci.example.yml`) |
| `.github/workflows/self-test.yml` | Tests this project itself |
| `ast-grep/`, `contract_checks/`, `crates/` | Rust code scanning, contract tests, Rust library |

CI blocks merges only when the jobs are set as **required checks** in branch protection (applied to admins too).

## Run the tool's own tests

```bash
node --test spectral/test/rules.test.mjs
```

```bash
python3 -m pytest scripts/ -q
```

## Not checked automatically

- Rules marked `Scan: AI`.
- Runtime behaviour: cookie attributes, the `Origin` check, transactions, auditing, per-object authorization.
