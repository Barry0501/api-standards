# api-standards

REST API conventions, and the tools that check them, so that **every API follows the conventions**, whether an ontology generator, an AI or a person wrote it.

Version: see [VERSION](VERSION) (currently `v1.5.0`). Design notes, the current state and the next steps are in [docs/purpose.md](docs/purpose.md); this README is the user guide.

![Runtime report, overview: totals, a summary, and a table of modules](docs/images/runtime-report-overview.png)

*The report's module view with a probe of a running backend: 40 APIs, 1421 checks. Each module has its own page; see [Reports](#reports).*

## At a glance

| | |
|---|---|
| **What it is** | 57 rules in [docs/rules.md](docs/rules.md), a machine check that is the same locally and in CI (the spec, and optionally a running instance), a runtime probe for people, and a Claude Code plugin that makes an AI follow all of it |
| **What a pass means** | The **OpenAPI spec** follows the 44 rules the machine can check and, when the runtime stage ran, a running instance passed `RES-006`, `STS-003`, `ERR-004` and `ERR-005`. It does **not** mean the API is compliant: the check does not read handler code. See [What is checked, and what is not](#what-is-checked-and-what-is-not) |
| **Where it fits** | Tier 1 of the ontology framework: what an API looks like on the wire. Tier 2 (the framework) covers what the API does. See [Place in the ontology framework](#place-in-the-ontology-framework) |
| **Status** | Direction changed on 2026-12-11; the rule decisions, the two-path workflow, the runtime gate, one waiver book for both tiers and the framework's criteria in the registry are applied (`v1.4.0`); every Group 1 rule now has a machine check. A service can add its own rules through the same gate (`v1.5.0`, [Project rules](#project-rules)). The generator and the tier 2 checks do not exist yet. See [Status and next steps](#status-and-next-steps) |

Contents: [Quick start](#quick-start) · [What is checked, and what is not](#what-is-checked-and-what-is-not) · [Reports](#reports) · [Place in the ontology framework](#place-in-the-ontology-framework) · [Status and next steps](#status-and-next-steps) · [Reference](#reference)

## Quick start

### 1. Install the Claude Code plugin

The repo is also a Claude Code plugin and marketplace. Install it once; it works in every repo and needs no clone:

```bash
claude plugin marketplace add Barry0501/api-standards
```

```bash
claude plugin install api-standards@api-standards
```

The repo is private, so Claude Code uses the git login already on the machine (for example `gh auth login` and `gh auth setup-git`).

| Skill | What it does |
|---|---|
| `/api-standards:setup` | One-time setup of a service repo (runs `scripts/init.py`) |
| `api-standards:api-workflow` | Starts by itself whenever Claude writes or changes an API: read the rules, change the ontology (or write the spec first for an API not generated from it), run the checks, independent review, report |
| `/api-standards:review` | The independent review: an agent that did not write the code lists every endpoint, grades each against every chapter of `rules.md`, and writes `.api-standards/review.md` and `review.json` (shown in the report) |
| `/api-standards:check` | Runs `scripts/local_check.py` and reports the result without calling an incomplete run a pass |
| `/api-standards:runtime-report` | Probes a running local copy of the API and adds the result to the report shown above, per module and API |
| `/api-standards:draft-spec` | Drafts the OpenAPI spec of an existing module that has none, from its code, as the code behaves today, so the check can grade it. For adopting an existing service; review the draft before committing it |

Without the plugin, run everything from a clone of this repo, as in the steps below.

### 2. Use it in a service repo

1. **Set up once.** `/api-standards:setup`, or `python3 <clone>/scripts/init.py --tenancy multi|single [--ci]`. It creates `api-standards.config.yaml`, `errors/catalog.yaml`, the [managed copies](#managed-copies), a `@AGENTS.md` block in `CLAUDE.md`, and adds `findings/` and `.api-standards/` to `.gitignore`. It never overwrites a file it did not create. Replace the placeholder owners in `.github/CODEOWNERS`.
2. **Write or change the API.** Read all of `docs/rules.md`. For a module in the ontology, change the ontology and run the framework's generator; do not hand-edit what it generates. For an API not generated from it, write the OpenAPI spec first. Take shared schemas by `$ref` from `api/common.yaml`; do not redefine them. Business error codes go in `errors/catalog.yaml`, each starting with the resource name.
3. **Run the check** until it exits 0:
   ```bash
   python3 <clone>/scripts/local_check.py
   python3 <clone>/scripts/local_check.py --runtime-url http://localhost:8000   # also probe a running, disposable instance
   ```
   Exit **0** pass, **1** violations, **2** (`INCOMPLETE`) the check could not run. Exit 2 is never a pass. Without a running instance the `runtime` line says `NOT RUN`, and `RES-006`, `STS-003`, `ERR-004`, `ERR-005` are left to the review. Without `service.routes_command` the `route coverage` line says `NOT RUN`: nothing compares the routes the code serves with the spec. Without `service.error_codes_command` and with no `x-error-codes` in the spec, the `error codes` line says `NOT RUN` too.
4. **Independent review** (`/api-standards:review`) of what the machine does not check: every rule marked `AI` or `CI + AI`, the `CI` rules the command does not cover, and "Rules without a code". An agent that did not write the code does it in three steps: list the endpoints, grade each against every chapter, report. The check report lists the rules it must cover.
5. **Commit on the base branch first.** The full check compares error codes with `base_branch` (ERR-003), so the repo needs at least one commit there.

### 3. Adopting on an existing service

A service that was written before the conventions fails its first run, usually by a lot: a spec in OpenAPI 3.0 or with camelCase fields, tables without the audit columns, routes the spec does not describe. That is the expected starting point, not a setup error. There is no baseline that hides the existing findings; work them down in this order:

1. **Coverage first.** Set `service.routes_command` so the check lists every route the code serves that no spec describes (`base.coverage`). [examples/routes/](examples/routes/README.md) has a ready recipe for Echo, Gin, chi, Express, FastAPI, Flask and Django, and `init.py` says which one fits. A spec that covers a tenth of the routes otherwise passes for the routes it leaves out. List health checks, metrics and docs pages in `service.infra_routes`.
2. **The spec.** Move it to OpenAPI 3.1, then fix the spec stage findings. A change on the wire (field names, response wrapping, status codes) breaks clients: version it (`/v2`) or agree it with the clients first.
3. **The tables.** `check_migrations.py` prints the missing columns by column (`version in 60 table(s)`): one migration per column fixes many tables. `migrations/.audit-exempt` is only for technical tables (audit log, idempotency keys, outbox), never to defer a business table.
4. **The code.** Run the independent review on one module at a time; it grades what the machine cannot see (error format, transactions, auditing, authorization).

## What is checked, and what is not

| Part | What it is | What it is good for |
|---|---|---|
| **Rules** | [docs/rules.md](docs/rules.md): 57 rules in 10 chapters, each with `Scan: CI`, `AI` or `CI + AI`. [AGENTS.md](AGENTS.md) is the short summary for agents, [CLAUDE.md](CLAUDE.md) the required workflow for Claude Code | Telling an AI how to write the API correctly from the start |
| **Machine check** | `scripts/check.py` (the gate) and `scripts/local_check.py` (one command on a developer machine): 44 rules checked on the OpenAPI spec with Spectral, plus error codes, migrations, waivers and managed copies; and, with a running instance, the [runtime stage](#runtime-stage) | A repeatable pass/fail, the same locally and in CI |
| **Runtime probe** | `scripts/probe_lib.py` with scenarios written for one service, and the runtime report | Seeing what the running API really returns, module by module. A view for people; the gate is the runtime stage |
| **Independent review** | Skill `review`: an agent that did not write the code reads it and grades it against `rules.md` in three steps: the 30 rules marked `AI` or `CI + AI`, plus "Rules without a code" | What no machine here can see: handlers, transactions, audit, authorization. Under the framework it is the independent review step, and the way to grade code not generated from the ontology |

### Rule groups

Set in [rules/registry.yaml](rules/registry.yaml), the only place a group is defined.

| Group | Meaning | Rules |
|---|---|---|
| 1 | Invariants: always blocking, never waived. Each has a machine check | 40 |
| 2 | Blocking unless an approved waiver is recorded ([Waivers](#waivers-group-2)) | 12 |
| 3 | Recommendations: printed, never blocking | 5 |

Chapters: `GEN` general, `URL` URLs, `MTH` methods, `STS` status codes, `RES` request and response structure, `DAT` data formats, `ERR` errors, `COL` pagination, filtering and sorting, `HDR` headers and session, `REL` reliability (transactions, audit, soft delete, jobs, timeouts). The registry also holds two engine codes: `ENG-001` (a check could not run or did not reach what it checks, fail-closed; the message says which) and `ENG-003` (a managed copy drifted).

### Not checked automatically

A passing machine check is **not** a claim that the API is compliant. These are left to the probe, to AI review and to people:

- Rules marked `Scan: AI`: all are Group 2 or 3 now (`GEN-003`, `REL-001`, `REL-007` moved to Group 2 on 2026-12-11 because no machine can check them).
- Handler code: nothing in the gate reads it. The runtime stage sees what the running instance answers to the requests it generates, not every code path.
- The service's own tests: run them in the service's CI.
- Runtime behaviour: cookie attributes, the `Origin` check, transactions, auditing, per-object authorization, tenant isolation, the acting user, sensitive data.
- Without a running instance (`runtime` line `NOT RUN`): `RES-006`, `STS-003`, `ERR-004`, `ERR-005`. With one, `STS-003` for a body ID of another tenant or a deleted object (needs test data of two tenants), and leaks on error paths the probes do not reach.

Under the framework, tier 2 is meant to cover most of the rest: comparing routes with the ontology at startup, validating responses, tenant and authorization tests. None of that is in this repo, and none of it exists yet.

### Runtime stage

`check.py` stage `base.runtime` probes a **running, disposable instance** with requests generated from the spec, so nothing is written per service. It runs when `runtime.base_url` is set in the config (with `runtime.start_command`, `check.py` starts the service, waits for it and stops it afterwards) or `--runtime-url` is given; add `base.runtime` to `required_stages` to make it mandatory.

| Rule | What it sends | Fails when |
|---|---|---|
| `RES-006` | For every JSON body: an array of an object's values (the field-by-position trap), an object for an array, `null` or a string for an object, at every level | The answer is not `400 INVALID_REQUEST` |
| `STS-003` | Broken JSON, empty and `text/plain` bodies, wrong scalar types, huge and negative numbers, values outside an enum or format, 100 000-character strings, bad query parameters, garbage path IDs | Any `5xx`, or no answer |
| `ERR-005` | (every error response of the run) | `error.trace_id` differs from `X-Request-Id` |
| `ERR-004` | (every error response of the run) | The body shows a stack trace, SQL, a file path or a library error name |

A probe answered `401`, `403`, `404`, `412` or `400 IF_MATCH_REQUIRED` stops before the body is read. When every `RES-006` probe of an operation stops there, the stage reports `ENG-001` (exit 2): the check could not run, which is never a pass. It is not a broken tool: the message names each operation, the statuses it got, and what each one means: `401` a session is missing (`runtime.cookie_env`, `runtime.auth: bearer`, `runtime.login_command`), `403` the test account lacks the permission, `404` the path or method is not served as the spec says or an ID in `runtime.path_params` does not exist, `412` the operation needs `If-Match`.

The requests are hostile on purpose. A host that is not local is refused unless `runtime.allow_non_local: true`. Like the Spectral stage, it has a **canary**: the same checks run against a fake service with planted faults (`scripts/runtime_canary.py`) and must find exactly those four rules, otherwise `ENG-001`. The fake service also serves as a demo: `python3 scripts/runtime_canary.py examples/orders.openapi.yaml 8000 [positional crash leak trace-id]`.

## Reports

`local_check.py` writes one report, `.api-standards/report.html` (one self-contained page, no script: it opens in any browser) and `.api-standards/report.json` (the same content for tools and AI agents). It is built in layers, and only the first decides the exit code:

| Layer | Source | Always there? |
|---|---|---|
| **Check** (the gate) | the steps of `local_check.py` | yes |
| **Modules** | the spec: every API, grouped by OpenAPI tag (or the first path segment), with its spec findings | yes, when the spec can be read |
| **Probe** | a probe of the running API (`probe-result.json`): what each API answered | when there is one |
| **Independent review** | the `review` skill (`review.json`): what reading the code found, per endpoint and chapter | when there is one |

The page has an overview (the result, the **To do** list, the steps, the modules, what was **not** checked), a page of violations with **how to fix** each one (hints in `rules/fixes.yaml`), a page for the independent review (its result and the checklist it must cover), and one page per module with each API's state from every layer. An API fails when any layer says so.

The To do list and the violations are grouped by where the fix lands (`kinds` in `rules/fixes.yaml`): **fix once, in a shared place**; **fix where it is**; **changes the API contract: decide first**. Review findings join the same groups. Paths are relative to the repo, so the file can be shared. The report never changes the exit code.

The probe and review files are read from the report directory (`probe-result.json`, `review.json`) or given with `--probe` and `--review`. A review of another commit than the one checked is marked stale. A file that cannot be read is named in the report and left out.

### The probe

The runtime stage gates four rules on a running instance; a probe shows a person everything a running API answers, from scenarios written for one service:

1. Copy `examples/probe_example.py`, a worked example for one service, and change the scenarios for yours. It uses `scripts/probe_lib.py`, which records requests and responses and applies the checks that hold for any response (status, headers, envelope, error shape, formats).
2. Run the probe against a **local, disposable** instance with test data: it sends invalid and hostile requests on purpose. Save the result as `.api-standards/probe-result.json`. One probe per module is fine: `Probe.save(path, append=True)` adds to the same file.
3. Run `local_check.py`: each module page now shows, per API, the calls the probe made and what came back.

The runtime stage needs a session to get past `401`: a test cookie in `runtime.cookie_env`, or, for a service that still uses bearer tokens, `runtime.auth: bearer` with `runtime.bearer_env`. With `runtime.start_command` the instance only exists during the check, so `runtime.login_command` logs in once it answers and prints the session. Bearer auth stays an `HDR-003` violation; this only lets the stage reach the handlers.

To run the probes with the check, in one command, set `runtime.probe_command` (see `docs/api-standards.config.example.yaml`). When the runtime stage runs (`runtime.base_url` or `--runtime-url`), `local_check.py` runs the command while the instance is up, after the stage's own requests, and passes `API_STANDARDS_BASE_URL`, `API_STANDARDS_ORIGIN` and `API_STANDARDS_PROBE_OUT`. The summary gets a `probes` line; the exit code stays the gate's. CI does not run the probes: they need test accounts and change data, and they are written per service, so they are a view, not the gate.

![A module page: totals, what to fix with hints, and each API's checks](docs/images/runtime-report-module.png)

`scripts/runtime_report.py --probe probe-result.json --spec <spec>` builds the same module pages on their own (no check run), in English or with `--lang vi` in Vietnamese. The probe is not a gate, and it has been tried on one backend so far.

## Place in the ontology framework

APIs are built from an ontology, as set out in the "API criteria control framework" document (criteria `API-01` to `API-32`). This repo is **tier 1** of that model; the framework is **tier 2**.

| | Tier 1: this repo | Tier 2: the framework |
|---|---|---|
| Answers | What the API looks like on the wire: URLs, data formats, envelope, errors, pagination, headers | What the API does: who may call it, which data it may expose, audit, limits, performance |
| Needs the ontology | No | Yes |
| Depends on the backend language | No (checks the spec and HTTP) | Yes (Semgrep, router guard, `RequestContext`) |
| Shared | `rules/registry.yaml` and `scripts/gate.py` give one verdict for both tiers; tier 2 writes `findings/framework.*.jsonl` | |

Dependencies go one way: the tier 2 generator produces specs that follow tier 1 (`$ref` to `common.yaml`, errors from the catalog). Tier 1 knows nothing of the ontology, so it also checks code that is not generated yet. A spec from the generator that fails tier 1 means the generator is wrong. Each rule belongs to one tier only; which framework criterion maps to which rule here is in [docs/purpose.md](docs/purpose.md), section 5.

## Status and next steps

On 2026-12-11 the direction changed: APIs are built from an ontology, and this repo is tier 1 of the framework. The three-step AI review (list the endpoints, grade each group, report) is no longer the main check; it is the independent review step and the way to grade code not generated from the ontology.

Decisions taken when comparing the two rule books, applied on 2026-12-11 (not yet released under a version tag):

- errors keep the `ERR-001` format, not RFC 9457 (no change needed);
- URLs start with the major version, `/v1`: new Group 1 rule `URL-001`, checked by Spectral;
- pagination stays `page`/`page_size`, with cursors only as in `COL-004` (no change needed);
- user data is sent with `Cache-Control: no-store` (`HDR-006`, no change needed);
- `Idempotency-Key` for critical writes (`HDR-004`) is now Group 1. Timeouts (`REL-007`) went to Group 1 too, then back to Group 2 the same day, because no machine check here can see them (see below).

Every Group 1 rule now has a machine check: `RES-006`, `STS-003`, `ERR-004` and `ERR-005` are gated by the [runtime stage](#runtime-stage); `GEN-003`, `REL-001` and `REL-007`, which only a reader of the code can judge, moved to Group 2.

The workflow (`CLAUDE.md`, `AGENTS.md`, the `api-workflow` skill, `init.py`) now has two paths: change the ontology and run the generator, or, for an API not generated from it, write the spec first. Both end with the check and the independent review (skill `review`).

Also on 2026-12-11, released as `v1.4.0`: Group 2 of both tiers uses one waiver book (`standards/waivers.yaml`, at most 14 days, with a compensating control), and `rules/registry.yaml` holds the framework's 22 criteria that no tier 1 rule owns (`policy: framework`).

Released as `v1.5.0`: a service that already has its own API standard can register it as [project rules](#project-rules), checked by the same command and gate.

Open items: running the runtime stage on a real service in CI, and running tier 1 on specs from the real generator, which does not exist yet. Details and order: [docs/purpose.md](docs/purpose.md), sections 5 to 9.

## Reference

### Commands

All scripts need python3. The checks also need node, npm and git. Tools are pinned in `tools.lock` and installed on first use into `~/.cache/api-standards/<VERSION>-<hash>/` (a Python venv with PyYAML via `pip --require-hashes`, and Spectral via `npm ci`); `API_STANDARDS_CACHE` changes the folder. Nothing is taken from the machine's own packages.

| Command | Purpose |
|---|---|
| `scripts/check.py` | The gate. Runs stages, writes `findings/<stage>.jsonl`, prints the verdict. `--spec [NAME=]PATH` (repeatable) and `--stage spec\|copies\|catalog\|runtime\|project` for a quick, partial check; `--runtime-url` to probe a running instance; `--format json` for agents and CI; `--emit-only` to write findings without a verdict |
| `scripts/local_check.py` | What a developer runs: `check.py` + error codes + migrations, then writes the report. `--spec` for one file, `--runtime-url` for the runtime stage, `--report-dir`, `--no-report` |
| `scripts/runtime_check.py`, `scripts/runtime_canary.py` | The [runtime stage](#runtime-stage), and its fake service (canary, tests, demo) |
| `scripts/gate.py` | The verdict over every `findings/*.jsonl`: Group 1 fails, Group 2 fails unless an approved, unexpired waiver matches, Group 3 is printed. Run by `check.py`; can be run alone after `check.py --emit-only` |
| `scripts/init.py` | One-command setup of a service repo (see [Quick start](#quick-start)) |
| `scripts/sync_copies.py` | `--write` creates or updates the [managed copies](#managed-copies), `--check` fails if one drifted from the version in use |
| `scripts/check_error_codes.py`, `scripts/check_migrations.py` | ERR-002 / ERR-003 (error codes against the catalog) and REL-002 (audit columns in SQL migrations) |
| `scripts/runtime_report.py` | The module pages of the [report](#reports), shared with `report.py`; on its own it builds them from a probe result and a spec |
| `scripts/project_config.py` | Validates the config and can emit the Spectral ruleset for it |
| `scripts/resolve_spec.py` | Resolves `$ref` in a spec and prints JSON |
| `scripts/toolchain.py` | `install` or `paths` for the pinned tools |

Exit code, for `check.py`, `gate.py` and `local_check.py`: **0** pass, **1** violations, **2** the check could not run (bad config, version mismatch, tool failure, base branch not found). Exit 2 is never a pass.

**A check that had nothing to check never passes.** Each place where an empty input could look like a pass says so instead:

| Empty input | What you see |
|---|---|
| A spec with no operation under `paths` | `GEN-001` (`spec-no-operations`) |
| No `service.routes_command` | `NOT RUN  route coverage` |
| `routes_command` whose routes `infra_routes` all leave out | `ENG-001` |
| No `x-error-codes` in the specs and no `error_codes_command` | `NOT RUN  error codes` |
| `error_codes_command` printing `[]` | `ENG-001` |
| No migrations directory, or no `CREATE TABLE` in it | `NOT RUN  migrations`; `check_migrations.py` exits 3, and the CI job passes with a warning annotation |
| A persistent `CREATE TABLE` the parser cannot read (`AS SELECT`, `PARTITION OF`) | `check_migrations.py` exits 2 and names it (`TEMP` tables are skipped) |
| Runtime: the spec has nothing to probe, or every GET probe stops at 401/403 | `ENG-001`: give the run a session (`runtime.cookie_env`) |

A `NOT RUN` line does not change the exit code; its `CI` rules move to the independent review's list in the report.

Stages of `check.py`, each writing its own findings file:

| Stage | Checks |
|---|---|
| `base.preflight` | Every configured spec exists and is OpenAPI 3.1 YAML (GEN-001); a 3.0 spec is reported and still checked by the other stages |
| `base.spec` | Spectral: OpenAPI structure and the conventions ruleset, per spec; then the **canary**: `examples/bad.openapi.yaml` must fail with exactly the rule codes in `examples/bad.expected-rules.txt`, otherwise the chain is broken (`ENG-001`) |
| `base.copies` | Managed copies are in step with the version in use: shared schema, `AGENTS.md`, PR template, CODEOWNERS (GEN-002, ENG-003) |
| `base.catalog` | Error codes from the specs (and from `service.error_codes_command`, if set) against the shared and the service catalog, and against the catalog at the merge base with `base_branch` (ERR-002, ERR-003) |
| `base.coverage` | Only with `service.routes_command`: every route the code serves is in a spec, and every spec operation is served (GEN-001). Paths are compared after the server URL path is added to the spec paths; `{id}` and `:id` placeholders match |
| `base.runtime` | Only with a running instance: the [runtime stage](#runtime-stage) (RES-006, STS-003, ERR-004, ERR-005), then its canary |
| `project.spec` | Only with `project_rules.spectral_ruleset`: the service's own Spectral ruleset, per spec; then the **witness**: `project_rules.sample` must pass both tier 1 and the project ruleset, otherwise `ENG-004` (exit 2); then the **canary**: on `bad_sample` the ruleset must report exactly `bad_expected`, otherwise `ENG-001`. See [Project rules](#project-rules) |
| `project.<name>` | Each command in `project_rules.checks`, after its `canary` |

A tool failure becomes a finding `ENG-001` and fails the run: there is no `|| true` and no "empty output means pass".

### Configuration

`api-standards.config.yaml` at the service root holds every input of the checks, so a local run and CI use the same settings (template: [docs/api-standards.config.example.yaml](docs/api-standards.config.example.yaml)). It describes the project; it cannot turn rules off or relax them. Unknown keys fail the check.

| Key | Meaning |
|---|---|
| `version` | `2` (version 1, with only `tenancy`, `plural_allowlist` and `session_cookie_name`, is still read) |
| `standards_version`, `standards_repo` | The api-standards tag the service uses (must equal this checkout's `VERSION`, else exit 2) and its `owner/name` |
| `specs` | One or more `{name, path}`; the name prefixes targets in the waiver book. Default `api` = `api/openapi.yaml` |
| `paths` | `common_schema` (`api/common.yaml`), `catalog` (`errors/catalog.yaml`), `waivers` (`standards/waivers.yaml`, the Group 2 waiver book of both tiers), `exceptions` (`api/exceptions.yaml`, the register before `v1.4.0`: an entry left there fails the gate) |
| `base_branch` | Branch for the released-error-codes comparison (default `main`) |
| `required_stages` | Extra stages the gate must see findings for |
| `tenancy` | `multi` (default: `tenant_id` required on every business table) or `single` |
| `session_cookie_name` | HDR-003: the cookie is `__Host-<name>`; default `session` |
| `plural_allowlist` | Resource nouns that do not end in "s", `me` and `settings` included: there is no shared list. Add a word only when it really is the resource name |
| `service` | Optional `error_codes_command` (prints `[{"code", "location"}]`), `routes_command` (prints `[{"method", "path", "location"}]`, full paths as a client calls them; turns on `base.coverage`), `infra_routes` (`/healthz`, `GET /metrics`, `/docs/*`: routes that are not a client API) |
| `runtime` | Optional, for the [runtime stage](#runtime-stage): `base_url`, `start_command`, `start_timeout_seconds`, `cookie_env`, `path_params`, `origin`, `allow_non_local`, `timeout_seconds` |
| `project_rules` | Optional, the service's own rules: `prefix`, `dir`, `doc`, `registry`, `spectral_ruleset`, `sample`, `bad_sample`, `bad_expected`, `checks`. See [Project rules](#project-rules) |

### Waivers (Group 2)

A Group 2 finding passes only with a waiver in `standards/waivers.yaml` (template: [docs/waivers.example.yaml](docs/waivers.example.yaml)) with `id`, `rule`, `target`, `reason`, `compensating`, `approved_by`, `created` and `expires`. One book serves both tiers: the conventions rules here and the framework's Group 2 criteria (`API-xx`). A waiver lasts at most 14 days and names a compensating control; past `expires` the finding fails again. The `target` is `<spec name>:<path in the spec>` (for example `api:paths./v1/tenant-settings.put`), `src:<file>` or an action id, matched as a prefix on whole segments. Group 1 and `ENG-*` codes are never waived. CODEOWNERS makes a backend lead approve every change to the book. **An AI does not add waivers: it asks the user.**

Up to `v1.3.0`, tier 1 used a separate register, `api/exceptions.yaml`, with a `review_date` and no time limit. It is no longer read: an entry left there fails the gate (exit 2) until it is moved to the waiver book.

### Project rules

A service that already has its own API standard can add it to the conventions as a third rule book, `policy: project` (design: [docs/purpose.md](docs/purpose.md), section 11). Project rules only add or tighten: they never replace, relax or turn off a rule of `docs/rules.md`, and when the two differ, `rules.md` wins.

Every file that can turn a project rule off lives in **one directory**, `project_rules.dir` (e.g. `standards/project/`), which CODEOWNERS protects as a whole.

| File in the service | Template | Role |
|---|---|---|
| `project_rules` in `api-standards.config.yaml` | [config example](docs/api-standards.config.example.yaml) | `prefix` (three capital letters, e.g. `ACM`), `dir`, the paths below, optional `checks` |
| `doc`, e.g. `standards/project/rules.md` | [docs/project-rules.example.md](docs/project-rules.example.md) | Rule text, one heading per code (`ACM-001`); the AI reads it with `rules.md` |
| `registry`, e.g. `standards/project/registry.yaml` | [docs/project-registry.example.yaml](docs/project-registry.example.yaml) | Group, scan and title per code; Spectral ids |
| `spectral_ruleset` (optional) | [docs/project.spectral.example.yaml](docs/project.spectral.example.yaml) | Spec rules (YAML or JSON), run on every spec in stage `project.spec`; custom functions and local `extends` inside `dir` |
| `sample` (with `spectral_ruleset`) | a copy of [examples/orders.openapi.yaml](examples/orders.openapi.yaml) | The witness: a spec that passes both tier 1 and the project ruleset. If it fails, `ENG-004`, exit 2: the two rule books may contradict each other |
| `bad_sample`, `bad_expected` (with `spectral_ruleset`) | [docs/project-bad.expected-rules.example.txt](docs/project-bad.expected-rules.example.txt) | The canary: the project ruleset must report on `bad_sample` exactly the codes in `bad_expected`, every Group 1 rule of the ruleset among them; otherwise `ENG-001` |
| `checks` (optional) | in the config example | Commands in any language, one stage `project.<name>` each; each prints `[{"rule", "target", "location", "message"}]` (`[]` when clean) and exits 0 or 1. `canary` runs the same check on a known-bad fixture and must report each Group 1 rule of the check; `files` lists the scripts it runs, inside `dir` |

- Project findings go through the same gate: Group 1 fails, Group 2 needs a waiver in the same waiver book, Group 3 is printed. Every project stage is required: one that did not run fails.
- A Group 1 project rule must have a machine check shown to fire (listed in `bad_expected`, or covered by a check with a `canary`); otherwise make it Group 2.
- The check stops with exit 2 when the prefix is taken by api-standards, a path is outside `dir`, the rule text and the registry list different codes, or a check reports a code it does not list.
- `local_check.py` prints a `project rules` line; the report lists the project rules marked `AI` or `CI + AI` for the independent review, which grades them as one more chapter.
- `sync_copies.py --write` gives `dir` an owner in CODEOWNERS (the backend leads); `check.py` fails (`ENG-003`) when it has none.
- Not covered: code outside `dir` that a check script imports or calls. The canaries catch a rule that stops firing on its fixture, not a change that skips only real code.

### Managed copies

A service keeps copies of a few files from this repo. `scripts/sync_copies.py --write` creates and updates them; `--check` (stage `base.copies`) fails when one drifted from the version the service uses.

| Copy in the service | Source here | How it is kept in step |
|---|---|---|
| `api/common.yaml` | `schemas/v1/common.yaml` | Identical (GEN-002) |
| `AGENTS.md` (or `CLAUDE.md`) | `AGENTS.md` | Managed block: identical between the begin and end markers; anything outside is the project's own |
| `.github/pull_request_template.md` | `docs/pull_request_template.md` | Managed block; links point to the service's `standards_repo` at its version |
| `.github/CODEOWNERS` | `docs/CODEOWNERS.example` | Every protected path, every spec and the project rules directory in the config, is listed with an owner; the owners are the project's own |

The shared error codes are not copied: `check_error_codes.py` reads them from this repo.

### CI (hard gate)

| File | Role |
|---|---|
| `.github/workflows/api-checks.yml` | Reusable workflow that a service repo calls (template: [docs/service-ci.example.yml](docs/service-ci.example.yml)) |
| `.github/workflows/self-test.yml` | Tests this project itself |

The workflow has two jobs and runs the same commands as a developer machine, so CI and a local run give the same verdict:

| Job | Runs | Covers |
|---|---|---|
| `contract` | `scripts/check.py --config <config_path>` | GEN-001, GEN-002, Spectral rules, managed copies, error codes (ERR-002, ERR-003 against the base branch), Group 2 waivers; with `runtime` in the config, the runtime stage (the optional secret `runtime_session_cookie` becomes `API_STANDARDS_SESSION_COOKIE`) |
| `migrations` | `scripts/check_migrations.py` | REL-002 |

Its inputs are `standards_repo`, `standards_ref` (must equal `standards_version` in the config), `config_path` and `migrations_dir`. The specs, paths and base branch come from `api-standards.config.yaml`, not from the workflow. Exit 1 (violations) and exit 2 (the check could not run) both fail the job.

CI blocks merges only when the jobs are set as **required checks** in branch protection (applied to admins too). The workflows have not run on GitHub with the current version yet.

### Versioning and release

- `VERSION` is the release version. `.claude-plugin/plugin.json` `version` must equal it, and the release tag `vX.Y.Z` must equal it (tests enforce both).
- A service pins the version in `standards_version`, and its CI checks out api-standards at the same tag. Bump it together with `sync_copies.py --write`.
- Plugin users update with `claude plugin marketplace update api-standards`, then `claude plugin update api-standards@api-standards`. Claude Code offers updates only when `version` in `plugin.json` changes.
- Released error codes are never removed and never change meaning (ERR-003).

### Repository contents

| Path | What it holds |
|---|---|
| `CLAUDE.md`, `AGENTS.md` | Required workflow for Claude Code, and the summary of the conventions for AI agents and developers |
| `docs/rules.md` | Rule text, the authoritative version. When `AGENTS.md` and `rules.md` differ, `rules.md` is right |
| `docs/purpose.md` | The one design document: purpose, role, decisions, known problems, next steps |
| `docs/*.example*`, `docs/pull_request_template.md`, `docs/CODEOWNERS.example` | Templates for a service repo: config, waiver book, error catalog, CI file, PR checklist, CODEOWNERS, project rules (text, registry, Spectral ruleset) |
| `docs/images/` | Screenshots used in this README |
| `rules/registry.yaml` | Group, policy and Spectral result ids of each rule |
| `rules/fixes.yaml` | How to fix each rule, shown next to a violation in the report |
| `schemas/v1/common.yaml` | Shared schemas (`Id`, `Timestamp`, `Date`, `Money`, `Pagination`, `CursorPagination`, `Error`, `Job`, ...) |
| `errors/catalog.yaml` | Shared error codes (`INVALID_REQUEST`, `NOT_FOUND`, `FORBIDDEN`, ...) |
| `examples/` | `orders.openapi.yaml` (compliant), `bad.openapi.yaml` (deliberately broken, used as the canary), `bad.expected-rules.txt`, `probe_example.py`, `routes/` (route recipes for `service.routes_command`, one per framework) |
| `eval/` | Samples with planted violations, answer keys and results of measuring AI review |
| `spectral/` | The Spectral ruleset (`rules.mjs`, `functions/`), the OpenAPI structure ruleset, and `test/rules.test.mjs` |
| `scripts/` | The checking tools and their tests (see [Commands](#commands)) |
| `skills/`, `.claude-plugin/` | The five Claude Code skills, plugin and marketplace manifests |
| `.github/workflows/` | `api-checks.yml` (reusable CI for a service) and `self-test.yml` (tests of this repo) |
| `VERSION`, `tools.lock` | The release version, and the pinned tool versions with checksums |

### Run the tool's own tests

```bash
node --test spectral/test/rules.test.mjs
```

```bash
python3 -m pytest scripts/ -q
```

The Python tests need `pytest` and `pyyaml`. One test checks the release tag and is skipped unless `HEAD` has a `v*` tag (or `RELEASE_TAG` is set).
