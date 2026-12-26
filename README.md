# api-standards

REST API conventions, an ontology and the tools that check them, so that **coding agents write APIs that follow a project's conventions and ontology instead of generic defaults** ([purpose](docs/purpose.md)). Every API follows the conventions, whether an ontology generator, an AI or a person wrote it.

Version: [VERSION](VERSION) (currently `v1.10.0`). Purpose: [docs/purpose.md](docs/purpose.md). Design, decisions and next steps: [docs/design.md](docs/design.md). Every command, stage and config key: [docs/reference.md](docs/reference.md).

## Why

- **APIs drift.** When a generator, AI agents and people each write endpoints, URLs, envelopes, errors, pagination and headers come out differently, and every client pays for it.
- **Written rules are not enough.** An AI follows a style guide most of the time; a reviewer misses what is not in front of them. Only a check that blocks the merge holds.
- **A green check can lie.** A tool that crashes, a spec that covers a tenth of the routes, a probe that never got past `401`: each looks like a pass unless the check is built to say otherwise.
- **The ontology framework needs a wire contract.** APIs are built from an ontology (tier 2: what an API does). The conventions are **tier 1**: what every API looks like on the wire, independent of the ontology and the backend language. The repo holds both (`ontology/` and `generator/` are tier 2).

## Benefits

| You get | Because |
|---|---|
| One rule book | 58 rules in [docs/rules.md](docs/rules.md), each with a code (`URL-003`), a group and who checks it (`CI`, `AI`, `CI + AI`) |
| The same verdict locally and in CI | One gate, `check.py`, with pinned tools (`tools.lock`) and one config file per service |
| Invariants that cannot be merged | Every Group 1 rule has a machine check; a Group 2 finding needs a time-limited waiver approved by a person |
| No silent pass | A step that could not run is `INCOMPLETE` (exit 2) or `NOT RUN`, never `PASS` |
| Fixes, not just failures | A report per module and API, with how to fix each violation |
| An AI that follows the rules | A Claude Code plugin: read the rules, change the source first, run the check, have a second agent review |
| Room for a team's own standard | A service can add its own rules through the same gate ([project rules](#project-rules)) |
| A path for old services | Route recipes, and a skill that drafts a spec from code |

What a pass means: the **OpenAPI spec** follows the 44 rules Spectral checks on it, its error codes are in the catalogs, and, when the runtime stage ran, a running instance passed `RES-006`, `RES-007`, `STS-003`, `ERR-004`, `ERR-005`, `HDR-003` (both credentials at once), `HDR-005`, `HDR-006`, `MTH-005` and `ERR-006`. It does **not** mean the API is compliant: the check does not read handler code. That is the independent review's job.

## Process

```
  change the API            check (machine)              review (AI)              merge
┌──────────────────┐   ┌────────────────────────┐   ┌────────────────────┐   ┌──────────────┐
│ ontology, then   │   │ local_check.py / CI:   │   │ a new agent grades │   │ CI passes;   │
│ generate         │──▶│ generate, spec,        │──▶│ every endpoint     │──▶│ Group 2 has  │
│ — or —           │   │ catalog, copies,       │   │ against every      │   │ an approved  │
│ spec, then code  │   │ coverage, runtime, ... │   │ chapter            │   │ waiver       │
└──────────────────┘   └────────────────────────┘   └────────────────────┘   └──────────────┘
         ▲                    │ FAIL: fix_list                │ FAIL / UNCLEAR
         └────────────────────┴───────────────────────────────┘
```

1. **Change the source first.** A module in the ontology: change the ontology and run the generator; never hand-edit what it generates. Any other API (no ontology yet, old code, integrations): write the OpenAPI 3.1 spec first, then the code.
2. **Check** until exit 0. Exit 1 is violations; exit 2 means the check could not run, never a pass.
3. **Independent review** by an agent that did not write the code: every rule marked `AI` or `CI + AI`, the `CI` rules the check did not cover, and the rules without a code (tenant, acting user, authorization, sensitive data).
4. **Merge** when CI passes. Group 2 findings need an approved waiver; Group 1 findings never get one.

## How

### Install the plugin (once per machine)

```bash
claude plugin marketplace add Barry0501/api-standards
```

```bash
claude plugin install api-standards@api-standards
```

The repo is private: Claude Code uses the machine's git login (`gh auth login`, `gh auth setup-git`). Without the plugin, run the scripts from a clone.

| Skill | Use it to |
|---|---|
| `/api-standards:onboard` | Read an existing service before setting it up: checklist, inventory, the owner's questions |
| `/api-standards:setup` | Set up a service repo once (runs `scripts/init.py`) |
| `api-standards:api-workflow` | Starts by itself when Claude writes or changes an API: the process above |
| `api-standards:query-first` | Starts before an edit of an ontology: asks the graph what the change touches |
| `/api-standards:check` | Run `local_check.py` and report it without calling an incomplete run a pass |
| `/api-standards:review` | The independent review; writes `api-standards/out/review.md` and `review.json` |
| `/api-standards:runtime-report` | Probe a running local copy and add the result to the report |
| `/api-standards:draft-spec` | Draft the spec of an existing module from its code, as the code behaves today |

### Set up a service (once)

```bash
python3 <clone>/scripts/init.py --tenancy multi
```

`--tenancy single` for a single-tenant service; `--ci` also writes the CI workflow. It puts the service's files of api-standards in one folder, `api-standards/` (`config.yaml`, `errors.yaml`, `common.yaml`; later `waivers.yaml`), adds the [managed copies](docs/reference.md#managed-copies) that tools read from fixed places (the `AGENTS.md` block in `CLAUDE.md`, the PR template, CODEOWNERS) and the `.gitignore` entry, and never overwrites a file it did not create. [Where a service keeps the files](docs/reference.md#where-a-service-keeps-the-files). Then replace the placeholder owners in `.github/CODEOWNERS` and commit on the base branch: `ERR-003` compares error codes with it.

### Check

```bash
python3 <clone>/scripts/local_check.py
```

```bash
python3 <clone>/scripts/local_check.py --runtime-url http://localhost:8000
```

The second form also probes a running instance; use only a local, disposable one with test data, since the requests are hostile on purpose. Each step prints `PASS`, `FAIL`, `ERROR` or `NOT RUN`, and the run writes `api-standards/out/report.html` (for people) and `report.json` (for agents; its `fix_list` says how to fix each rule). A `NOT RUN` step leaves its rules to the review:

| Step | Runs when |
|---|---|
| `route coverage` | `service.routes_command` is set: compares the routes the code serves with the specs |
| `runtime` | `runtime.base_url` is set or `--runtime-url` is given |
| `error codes` | the specs declare `x-error-codes`, or `service.error_codes_command` is set |
| `migrations` | `migrations/` holds SQL with `CREATE TABLE` (audit columns, `REL-002`) |

### Review

Run `/api-standards:review` after the check passes. The agent lists every endpoint, grades each against every chapter, and reports `PASS`, `FAIL` or `UNCLEAR` with the cells it could not determine. Its result appears in the same report. Fix, then check and review again what changed.

### CI

Call the reusable workflow `.github/workflows/api-checks.yml` from the service (template: [docs/service-ci.example.yml](docs/service-ci.example.yml)). It runs the same `check.py` and `check_migrations.py` as a developer machine, and blocks merges only when its jobs are **required checks** in branch protection.

### Adopting on an existing service

Read the service first (from `v1.10.0`):

```bash
python3 <clone>/scripts/onboard.py status --root <service>
```

`status` lists what is missing and the command that fixes it. `scan` records the routes, specs, tables and error codes it can read, `questions` and `answer` record what only the owner can decide, and `init.py` then writes the setup from those answers, refusing while a question is open. Details: [reference](docs/reference.md#onboarding).

The first run on an old service fails, usually by a lot. That is the starting point, not a setup error, and no baseline hides the findings. To see whether the number goes down, run [`scripts/trend.py`](docs/reference.md#trend) after the check. Work them down in this order:

1. **Coverage.** Set `service.routes_command` from a [route recipe](examples/routes/README.md) (Echo, Gin, chi, Express, FastAPI, Flask, Django, Axum; `onboard.py status` and `init.py` name the one that fits). List health, metrics and docs routes in `service.infra_routes`.
2. **Spec.** For a module with no spec, `/api-standards:draft-spec` writes one from the code as it behaves today. Move old specs to OpenAPI 3.1. A change on the wire breaks clients: version it (`/v2`) or agree it with them first.
3. **Tables.** `check_migrations.py` groups the missing audit columns by column (`version in 60 table(s)`): one migration per column fixes many tables. `migrations/.audit-exempt` is only for technical tables (audit log, idempotency keys, outbox).
4. **Code.** Review one module at a time.

## What

### Rules

[docs/rules.md](docs/rules.md) is the authoritative text; [AGENTS.md](AGENTS.md) is the summary for agents. Groups are set only in [rules/registry.yaml](rules/registry.yaml).

| Group | Meaning | Rules |
|---|---|---|
| 1 | Invariants: always block, never waived, each has a machine check | 46 |
| 2 | Block unless an approved waiver is recorded | 8 |
| 3 | Recommendations: printed, never block | 4 |

Chapters: `GEN` general, `URL` URLs, `MTH` methods, `STS` status codes, `RES` request and response, `DAT` data formats, `ERR` errors, `COL` collections, `HDR` headers and session, `REL` reliability. Engine codes: `ENG-001` a check could not run (fail-closed), `ENG-003` a managed copy drifted, `ENG-004` project rules contradict the conventions.

### Who checks what

| Checker | Covers | Does not see |
|---|---|---|
| **Spec** (Spectral) | 44 rules on the OpenAPI spec; a canary must fail on `examples/bad.openapi.yaml` with exactly the expected codes | Anything the spec does not say |
| **Generate** (with `ontology` in the config) | The ontology (`ONT-001` to `ONT-008`), and that the generated specs are exactly what it gives (`GEN-001`) | Whether the code does what the ontology says |
| **Catalog, copies, coverage, migrations** | `ERR-002`, `ERR-003`, `GEN-002`, `GEN-001` (routes against specs), `REL-002` | Code paths |
| **Runtime stage** | `RES-006`, `RES-007`, `STS-003`, `ERR-004`, `ERR-005`, `HDR-003` (both credentials at once), `HDR-005`, `HDR-006`, `MTH-005`, `ERR-006` on a running instance, with its own canary | Paths the generated requests do not reach; data of two tenants |
| **Independent review** (AI) | The 31 rules marked `AI` or `CI + AI` (5 of them `AI` only, all Group 2), and the rules without a code | Nothing is run |
| **Probe** (written per service) | What each API answers, as a view for people | Not a gate |

No tool here checks the service's own tests, cookie attributes, the `Origin` check, transactions, auditing, per-object authorization or tenant isolation at runtime. Tier 2 of the framework is meant to cover most of it; none of that exists yet.

### Report

`api-standards/out/report.html` is one page with no script. Its layers: **Check** (the only one that decides the exit code), **Modules** (every API in the spec), and **Probe** and **Independent review** when there are results. Violations are grouped by where the fix lands: fix once in a shared place, fix where it is, or changes the contract (decide first). Probe and review results are read from the report directory (`probe-result.json`, `review.json`) or given with `--probe` and `--review`; a review of another commit than the one checked is marked stale.

![Report overview: totals, a summary, and a table of modules](docs/images/runtime-report-overview.png)

### Waivers (Group 2)

One book, `api-standards/waivers.yaml` (template: [docs/waivers.example.yaml](docs/waivers.example.yaml)), for both tiers. A waiver names the rule, the target, a reason, a compensating control and an approver, and lasts **at most 14 days**. Group 1 and `ENG-*` findings are never waived. **An AI never adds a waiver: it asks the user.**

### Breaking changes (API-11)

Each spec is compared with the same spec at the merge base (`oasdiff`, pinned in `tools.lock`). A breaking change fails the check (Group 1) unless the change lives in a new major version next to the old one (`/v2` beside `/v1`; removing `/v1` is still breaking, also after it was marked `deprecated`) or an owner approved it in `standards/breaking-changes.yaml`: one kind of change on the operations it names, at most 30 days. **An AI never writes an approval: it asks the user.** Without a merge base or without oasdiff the stage is NOT RUN, never a pass. Details: [reference](docs/reference.md#breaking-changes-api-11).

### Project rules

A service with its own standard adds it as a third rule book (`policy: project`, codes such as `ACM-001`), run by the same gate, waiver book, report and review. Project rules only add or tighten; when they differ, `rules.md` wins. Every file that can turn one off lives in one directory that CODEOWNERS protects. A witness spec must pass both rule books, otherwise `ENG-004`. Templates: `docs/project-*.example.*`. Details: [docs/reference.md](docs/reference.md#project-rules); design: [docs/design.md](docs/design.md), section 11.

### Repository

| Path | Holds |
|---|---|
| `docs/rules.md`, `AGENTS.md`, `CLAUDE.md` | The rules, the summary for agents, the workflow for Claude Code in this repo |
| `docs/purpose.md` | What the project is for |
| `docs/design.md`, `docs/reference.md` | Design and next steps; commands, stages, config, CI |
| `CONTEXT.md`, `rulings.json` | The terms of the repo; every decision with an id, whether it still holds and what checks it |
| `docs/*.example*`, `docs/pull_request_template.md` | Templates for a service: config, waivers, catalog, CI, CODEOWNERS, PR checklist, project rules |
| `rules/` | `registry.yaml` (group, policy, tool ids), `fixes.yaml` (how to fix each rule) |
| `schemas/v1/common.yaml`, `errors/catalog.yaml` | Shared schemas and shared error codes |
| `spectral/` | The ruleset and its tests |
| `ontology/`, `generator/`, `graph/` | Tier 2: the meta-schema and its checks; the OpenAPI generator; the graph an agent queries before it writes |
| `scripts/` | The checks, the report, setup, and their tests |
| `examples/` | `orders.openapi.yaml` (compliant), `auth.openapi.yaml` (compliant: login, refresh and logout on both channels), `bad.openapi.yaml` (the canary), `probe_example.py`, `routes/` |
| `skills/`, `.claude-plugin/` | The eight skills, and the plugin and marketplace manifests |
| `eval/` | Measurements of the AI review |

### Status

Released: `v1.4.0` (runtime gate, one waiver book for both tiers, framework criteria in the registry), `v1.5.0` (project rules, route recipes, `draft-spec`), `v1.6.0` (`HDR-005`, `HDR-006`, `HDR-008`, `MTH-005` moved to Group 1), `v1.7.0` (`ERR-006` moved to Group 1), `v1.8.0` (`RES-007`, a request body size limit, added to Group 1) `v1.9.0` (`HDR-003` allows a bearer token for clients that are not browsers) and `v1.10.0` (the breaking-change gate `API-11`, the OpenAPI generator and stage `base.generate`, `onboard.py`, one `api-standards/` folder per service, the graph and `query-first`). The ontology is still a draft. Not done: generated DTOs and handler skeletons, the other tier 2 checks, and a run of the runtime stage and of `api-checks.yml` on a real service. Details: [docs/design.md](docs/design.md), sections 8 and 9.

### Release and tests

`VERSION`, `version` in `.claude-plugin/plugin.json` and the release tag must be equal; tests enforce it. A service pins `standards_version` and runs `sync_copies.py --write` when it moves to a new one. Plugin users update with `claude plugin marketplace update api-standards`, then `claude plugin update api-standards@api-standards`.

```bash
node --test spectral/test/rules.test.mjs
```

```bash
python3 -m pytest scripts/ -q
```

```bash
python3 -m pytest ontology/ -q
```

```bash
python3 -m pytest generator/ -q
python3 -m pytest graph/ -q
```

The Python tests need `pytest` and `pyyaml`. The release tag test is skipped unless `HEAD` has a `v*` tag or `RELEASE_TAG` is set.
