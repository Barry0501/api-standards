# api-standards reference

Every command, stage, config key and file of the checks. The overview (why, process, how) is in the [README](../README.md); design and decisions are in [design.md](design.md).

Contents: [Commands](#commands) · [Configuration](#configuration) · [Runtime stage](#runtime-stage) · [The probe](#the-probe) · [Waivers](#waivers-group-2) · [Project rules](#project-rules) · [Managed copies](#managed-copies) · [CI](#ci-hard-gate) · [Versioning and release](#versioning-and-release) · [Not checked automatically](#not-checked-automatically) · [Place in the ontology framework](#place-in-the-ontology-framework)

## Commands

All scripts need python3. The checks also need node, npm and git. Tools are pinned in `tools.lock` and installed on first use into `~/.cache/api-standards/<VERSION>-<hash>/` (a Python venv with PyYAML via `pip --require-hashes`, Spectral via `npm ci`, and `oasdiff` as a release binary checked against its pinned sha256); `API_STANDARDS_CACHE` changes the folder. Nothing is taken from the machine's own packages.

| Command | Purpose |
|---|---|
| `scripts/check.py` | The gate. Runs stages, writes `findings/<stage>.jsonl`, prints the verdict. `--spec [NAME=]PATH` (repeatable) and `--stage generate\|spec\|copies\|catalog\|breaking\|coverage\|runtime\|project` for a quick, partial check; `--runtime-url` to probe a running instance; `--format json` for agents and CI; `--emit-only` to write findings without a verdict |
| `scripts/local_check.py` | What a developer runs: `check.py` + error codes + migrations, then writes the report. `--spec` for one file, `--runtime-url` for the runtime stage, `--root`, `--migrations <dir>`, `--probe` and `--review` (files for the [report](../README.md#report)), `--report-dir`, `--no-report`. Run inside this repo, the error codes step reads the samples' business codes from `docs/catalog.example.yaml` |
| `scripts/trend.py` | Better or worse than last time: records one reading per run in `api-standards/out/history.jsonl` and compares it. See [Trend](#trend) |
| `scripts/runtime_check.py`, `scripts/runtime_canary.py` | The [runtime stage](#runtime-stage), and its fake service (canary, tests, demo) |
| `scripts/gate.py` | The verdict over every `findings/*.jsonl`: Group 1 fails, Group 2 fails unless an approved, unexpired waiver matches, Group 3 is printed. Run by `check.py`; can be run alone after `check.py --emit-only` |
| `scripts/init.py` | One-command setup of a service repo (see [How](../README.md#how)) |
| `scripts/onboard.py` | Reads an existing service before its setup: see [Onboarding](#onboarding) |
| `scripts/route_recipes.py` | Detects the service's framework for `init.py` and names the [route recipe](../examples/routes/README.md) to copy for `service.routes_command` |
| `scripts/sync_copies.py` | `--write` creates or updates the [managed copies](#managed-copies), `--check` fails if one drifted from the version in use |
| `scripts/check_error_codes.py`, `scripts/check_migrations.py` | ERR-002 / ERR-003 (error codes against the catalog) and REL-002 (audit columns in SQL migrations) |
| `scripts/runtime_report.py` | The module pages of the [report](../README.md#report), shared with `report.py`; on its own it builds them from a probe result and a spec |
| `scripts/project_config.py` | Validates the config and can emit the Spectral ruleset for it |
| `scripts/resolve_spec.py` | Resolves `$ref` in a spec and prints JSON |
| `scripts/toolchain.py` | `install` or `paths` for the pinned tools |
| `generator/generate.py` | Writes the OpenAPI specs of a service's ontology modules, and their error codes into the service catalog: `--service .`. See [ontology/README.md](../ontology/README.md#using-it-in-a-service) |
| `graph/graph.py` | `build`, `lint`, `query` (roadmap phase 3). See [graph/README.md](../graph/README.md) |
| `ontology/check_ontology.py`, `ontology/check_conformance.py` | Check ontology files against the meta-schema and `ONT-001` to `ONT-008`; compare an OpenAPI spec with the module it is generated from |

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
| `base.generate` | Only with `ontology` in the config, and then required: the ontology is valid (`ONT-xxx`), and every generated spec is exactly what the ontology gives and is listed under `specs` (GEN-001: a hand edit, a stale or missing file, a file no module gives any more, a module error code missing from the catalog) |
| `base.spec` | Spectral: OpenAPI structure and the conventions ruleset, per spec; then the **canary**: `examples/bad.openapi.yaml` must fail with exactly the rule codes in `examples/bad.expected-rules.txt`, otherwise the chain is broken (`ENG-001`) |
| `base.copies` | Managed copies are in step with the version in use: shared schema, `AGENTS.md`, PR template, CODEOWNERS (GEN-002, ENG-003) |
| `base.catalog` | Error codes from the specs (and from `service.error_codes_command`, if set) against the shared and the service catalog, and against the catalog at the merge base with `base_branch` (ERR-002, ERR-003) |
| `framework.breaking` | API-11 (tier 2, run as a subprocess: `framework/check_breaking.py`). Each spec against the same spec at the merge base with `base_branch`, with the `oasdiff` pinned in `tools.lock`. `$ref`s are resolved first and the server path (`/v1`) is added to the path keys, so an operation is known by the path a client calls. `deprecated` and `x-stability-level` are removed from both sides before the comparison, because oasdiff forgives breaks behind them: **removing a deprecated operation, field or parameter needs an approval like any other removal** (the change id still reads `...-without-deprecation`). A breaking change is a Group 1 finding unless an owner approved it in `paths.breaking_changes`; a new major version next to the old one (`/v2` beside `/v1`) is not breaking, but removing `/v1` is. The run is classed `major` (a breaking change or a new major version), `minor` (operations or optional fields added, or a new spec) or `patch`, shown in the notes and `findings/_run.json`. **Without a merge base (not a git repo, base branch missing) or without oasdiff it is NOT RUN: a note, never a pass, and exit 2 when `framework.breaking` is in `required_stages`.** See [Breaking changes](#breaking-changes-api-11) |
| `base.coverage` | Only with `service.routes_command`: every route the code serves is in a spec, and every spec operation is served (GEN-001). Paths are compared after the server URL path is added to the spec paths; `{id}` and `:id` placeholders match |
| `base.runtime` | Only with a running instance: the [runtime stage](#runtime-stage) (RES-006, RES-007, STS-003, ERR-004, ERR-005, HDR-003, HDR-005, HDR-006, MTH-005, ERR-006), then its canary |
| `project.spec` | Only with `project_rules.spectral_ruleset`: the service's own Spectral ruleset, per spec; then the **witness**: `project_rules.sample` must pass both tier 1 and the project ruleset, otherwise `ENG-004` (exit 2); then the **canary**: on `bad_sample` the ruleset must report exactly `bad_expected`, otherwise `ENG-001`. See [Project rules](#project-rules) |
| `project.<name>` | Each command in `project_rules.checks`, after its `canary` |

A tool failure becomes a finding `ENG-001` and fails the run: there is no `|| true` and no "empty output means pass".

### Breaking changes (API-11)

`api-standards/breaking-changes.yaml` (`paths.breaking_changes`) lists the breaking changes that owners accepted. Group 1 is never waived, so this is not the waiver book: an approval names **one kind of change** and the operations it covers, so it cannot cover more than it was written for.

```yaml
approvals:
  - id: BC-001
    operation: "GET /v1/orders/{order_id}"          # METHOD /path as a client calls it; `*` and a path glob are allowed
    change: response-required-property-removed       # one oasdiff change id, no wildcard (the finding's message names it)
    reason: "the three consumers agreed on 2026-12-15"
    approved_by: "@backend-leads"
    created: 2026-12-18
    expires: 2026-12-31                               # at most 30 days after created
```

An approval that matches nothing, or has expired, is reported as a note: remove it. A malformed file is exit 2, never "approve nothing" or "approve everything". `created` is dated the day the owner gives it: a date up to one day after today (UTC) is accepted for time zones ahead of UTC, and more than one day ahead is exit 2. CODEOWNERS gives the file to the backend leads and the client representatives ([CODEOWNERS.example](CODEOWNERS.example)). **An AI never writes an approval: it asks the user.** oasdiff runs on spec files with no external reference, in an empty directory with its own home, and never reads the network.

## Trend

```bash
python3 <api-standards>/scripts/local_check.py
python3 <api-standards>/scripts/trend.py          # reads api-standards/out/report.json
```

`trend.py` also reads the output of `check.py --format json` (`--report result.json`); run it right after, since that output has no commit and no time. Each run appends one line to `api-standards/out/history.jsonl` (earlier lines are never rewritten): commit, `standards_version`, verdict, finding counts by rule, module and kind of fix, the steps that ran, and the waivers that expire within 3 days. A waived finding is still counted, so a waiver never looks like a fix.

The comparison is with the last reading of the **same rules** (`standards_version`, and a hash of the registry, the Spectral ruleset and `tools.lock`) from the same kind of input, skipping `incomplete` ones:

| Status | When | Exit |
|---|---|---|
| `baseline` | No such reading: the first run, or the rules changed | 0 |
| `improved` | Fewer findings in total, and no rule or module has more | 0 |
| `ok` | The same counts | 0 |
| `worsened` | Some rule or module has more findings, whatever the total does | 1 |
| `incomplete` | A step of this run broke, or a step that ran then did not run now | 2 |

A report with no findings at all because the spec step did not finish gives no reading (exit 2, nothing appended), and so does a history line that cannot be read. A service that stops running a step for good stays `incomplete` until its history file is moved away. A change to the checkers' own code under the same version and rules is not detected.

`report.html` shows one line under the result when the history exists, such as "7 findings, 3 fewer than the run of 2026-12-10 on abc1234". The trend hides no finding and never changes the exit code of `check.py` or `local_check.py`. `history.jsonl` stays local unless the service commits it or keeps it as a CI artifact.

## Onboarding

`scripts/onboard.py` reads an existing service before `init.py` writes its setup. From `v1.10.0`. Every command takes `--root <service>`.

| Command | Does | Writes | Exit |
|---|---|---|---|
| `status` (default) | Checklist: done, missing or to look at, each with the command that fixes it. Runs no code of the service; `--json` for agents | Nothing | 0 |
| `scan` | Inventory of routes, specs, tables (audit columns, `tenant_id`), error codes, the service's own standard and ontology files, and the routes compared with the spec operations | `api-standards/out/onboard/inventory.json` | 0; 2 when a source it was pointed at cannot be read |
| `questions` | The questions only the owner can decide (`--format markdown` for a sheet; `--all` also shows the answered ones, to change one) | `api-standards/out/onboard/pending.json` | 0 |
| `answer --file <answers.json>` | Records the choices; all or none, and a stale or unknown fingerprint is refused | `api-standards/onboarding.yaml`, to commit | 0; 2 when refused |

- **Declared commands only.** `scan` runs `--routes-command` and `--error-codes-command`, or `service.*` of the config. A command that names a path outside the service (absolute, `~` or `..`) is used for the scan and not recorded. It does not guess routes from the code itself.
- **A source is `READ`, `NOT RUN` or `ERROR`**, with the reason. A spec that was named and is missing, a file that starts like a spec and does not parse, or a reference that cannot be followed is `ERROR`. `NOT RUN` is not "none", and `READ` is what could be read, not proof that it is everything.
- **Which spec:** `--spec` (repeatable), else the specs of the config, else the answer to `spec-files`, else the only OpenAPI 3 file with paths. Several candidates are never chosen between.
- **Questions** come from evidence: `tenancy`, `spec-files`, `rule-conflict` (the service differs on the wire from Group 1 rules: error format, the `data` + `pagination` envelope, field or path parameter case, routes without `/v<n>`; read from specs and the route list, not from handler code; `scan` and `questions` say what could not be read, e.g. error responses with no body in the spec), `own-standard`, `infra-routes`, `resource-nouns`. Similar names are never linked, so "one resource under two names" or "two codes with one meaning" stay with the independent review.
- **`init.py` follows the answers.** It refuses while a question is open (whether or not `questions` was run), while the scan has an `ERROR`, in a checkout that has the answers but no inventory and no config yet (run `scan`), when `--tenancy` contradicts the answer, after `rule-conflict: wait`, and `--ci` after `rule-conflict: trial`. A new config takes `tenancy`, `specs`, `plural_allowlist`, `service.infra_routes` and the declared commands from them. A service that never ran `onboard.py` is set up as before.

## Where a service keeps the files

| In `api-standards/` | What |
|---|---|
| `config.yaml` | Every input of the checks ([Configuration](#configuration)) |
| `common.yaml` | The shared schemas, a [managed copy](#managed-copies) |
| `errors.yaml` | The service's own business error codes |
| `waivers.yaml`, `breaking-changes.yaml` | What an owner accepted |
| `onboarding.yaml` | The owner's answers during [onboarding](#onboarding) |
| `print-routes/` | The route command, copied from a [recipe](../examples/routes/README.md) |
| `out/` | Reports and the inventory. Not committed |

Outside the folder, because a tool reads them from a fixed place: `AGENTS.md`, `CLAUDE.md`, `.gitignore` and the files under `.github/`; and `findings/` (not committed), where both tiers write for the same gate. The service's own specs stay where they are.

From `v1.10.0`: a workflow pinned to an earlier tag does not find `api-standards/config.yaml`, so set up a new service from a release that has the folder.

A service set up before the folder has `api-standards.config.yaml` at its root, or a file of ours at an old place when it ran on the defaults, and keeps its places: `api/common.yaml`, `errors/catalog.yaml`, `standards/`, `.api-standards/` and `findings/`. Nothing has to move. To move, move the files, change the `$ref`s to `common.yaml` in the specs and `paths` in the config, and run `sync_copies.py --write`. A service with both configs is refused, unless `--config` names one.

## Configuration

`api-standards/config.yaml` holds every input of the checks, so a local run and CI use the same settings (template: [docs/api-standards.config.example.yaml](api-standards.config.example.yaml)). It describes the project; it cannot turn rules off or relax them. Unknown keys fail the check.

| Key | Meaning |
|---|---|
| `version` | `2` (version 1, with only `tenancy`, `plural_allowlist` and `session_cookie_name`, is still read) |
| `standards_version`, `standards_repo` | The api-standards tag the service uses (must equal this checkout's `VERSION`, else exit 2) and its `owner/name` |
| `specs` | One or more `{name, path}`; the name prefixes targets in the waiver book. Default `api` = `api/openapi.yaml` |
| `paths` | `common_schema` (`api-standards/common.yaml`), `catalog` (`api-standards/errors.yaml`), `waivers` (`api-standards/waivers.yaml`, the Group 2 waiver book of both tiers), `breaking_changes` (`api-standards/breaking-changes.yaml`), `exceptions` (`api/exceptions.yaml`, the register before `v1.4.0`: an entry left there fails the gate) |
| `base_branch` | Branch for the released-error-codes comparison (default `main`) |
| `required_stages` | Extra stages the gate must see findings for |
| `tenancy` | `multi` (default: `tenant_id` required on every business table) or `single` |
| `session_cookie_name` | HDR-003: the session cookie is `__Host-<name>`; default `session`. The bearer scheme needs no setting |
| `plural_allowlist` | Resource nouns that do not end in "s", `me` and `settings` included: there is no shared list. Add a word only when it really is the resource name. It does not accept a root action: the first segment after the version is checked as a resource, so `POST /v1/login` returning `200` still fails MTH-003; only `search` on a `POST`-only path is exempt (URL-003) |
| `path_prefixes` | First path segments that group resources and name none themselves, e.g. `admin` in `/admin/orders`: URL-003 does not ask them to be plural, URL-008 does not count them as a level. From `v1.10.0` |
| `service` | Optional `error_codes_command` (prints `[{"code", "location"}]`), `routes_command` (prints `[{"method", "path", "location"}]`, full paths as a client calls them; turns on `base.coverage`), `infra_routes` (`/healthz`, `GET /metrics`, `/docs/*`: routes that are not a client API) |
| `runtime` | Optional, for the [runtime stage](#runtime-stage): `base_url`, `start_command`, `start_timeout_seconds`, `cookie_env`, `auth` (`cookie` or `bearer`), `bearer_env`, `login_command`, `path_params`, `origin`, `allow_non_local`, `timeout_seconds`; `probe_command` and `probe_timeout_seconds` for the [probe](#the-probe) |
| `ontology` | Optional, for specs generated from an ontology: `dir` (the `*.ontology.yaml` files) and `out` (where the specs go, default `api`). Turns on `base.generate`. From `v1.10.0` |
| `project_rules` | Optional, the service's own rules: `prefix`, `dir`, `doc`, `registry`, `spectral_ruleset`, `sample`, `bad_sample`, `bad_expected`, `checks`. See [Project rules](#project-rules) |

## Runtime stage

`check.py` stage `base.runtime` probes a **running, disposable instance** with requests generated from the spec, so nothing is written per service. It runs when `runtime.base_url` is set in the config (with `runtime.start_command`, `check.py` starts the service, waits for it and stops it afterwards) or `--runtime-url` is given; add `base.runtime` to `required_stages` to make it mandatory.

| Rule | What it sends | Fails when |
|---|---|---|
| `RES-006` | For every JSON body: an array of an object's values (the field-by-position trap), an object for an array, `null` or a string for an object, at every level | The answer is not `400 INVALID_REQUEST` |
| `RES-007` | For every operation with a JSON body: one valid JSON body of 1 MiB + 1 KiB | The answer is not `413 PAYLOAD_TOO_LARGE`. A server that closes the connection on the body has refused it and passes |
| `STS-003` | Broken JSON, empty and `text/plain` bodies, wrong scalar types, huge and negative numbers, values outside an enum or format, 100 000-character strings, bad query parameters, garbage path IDs | Any `5xx`, or no answer |
| `ERR-005` | (every error response of the run) | `error.trace_id` differs from `X-Request-Id` |
| `ERR-004` | (every error response of the run) | The body shows a stack trace, SQL, a file path or a library error name |
| `ERR-006` | (every `422` of the run) | `details` is empty, an entry lacks a `field` path or an `issue` from `issues` in `errors/catalog.yaml`, or a body field the probe made invalid (a required field left out, a value the schema forbids) is not named |
| `HDR-003` | When the spec declares both schemes: each `GET` that needs a session, once with the session cookie and a bearer token together (a made-up value for one the run does not hold). Writes are left to the review, since a service that accepts the request would carry it out | Not `400 INVALID_REQUEST`. A `401` fails too: the server looked at one of the values. When the plain `GET` got the same `400`, the run proves nothing and a note names the operation |
| `HDR-005` | Every operation that declares `If-Match`: once without it, once with the stale `If-Match: "0"` (`DELETE` probes last) | Not `400 IF_MATCH_REQUIRED`, or not `412 VERSION_CONFLICT` |
| `HDR-006` | (every response of an operation that needs a session or is a token issuer; plus one plain request per `GET`) | No `Cache-Control: no-store`, unless the operation is `x-shared-data: true` (never for a token issuer). A token issuer gets only bad bodies, so only its refusals are seen |
| `MTH-005` | Every `PUT` body with one required field left out | Not `422` |

A probe answered `401`, `403`, `404`, `412` or `400 IF_MATCH_REQUIRED` stops before the body is read. When every `RES-006` probe of an operation, or its `RES-007` probe, stops there, the stage reports `ENG-001` (exit 2): the check could not run, which is never a pass. It is not a broken tool: the message names each operation, the statuses it got, and what each one means: `401` a session is missing (`runtime.cookie_env`, `runtime.auth: bearer`, `runtime.login_command`), `403` the test account lacks the permission, `404` the path or method is not served as the spec says or an ID in `runtime.path_params` does not exist, `412` the operation needs `If-Match`.

The requests are hostile on purpose. A host that is not local is refused unless `runtime.allow_non_local: true`. Like the Spectral stage, it has a **canary**: the same checks run against a fake service with planted faults (`scripts/runtime_canary.py`) and must find exactly the rules of the table above, otherwise `ENG-001`. They also run against a correct fake service that checks credentials and serves `examples/auth.openapi.yaml`, whose operations accept different schemes, and must find nothing. The fake service also serves as a demo: `python3 scripts/runtime_canary.py examples/orders.openapi.yaml 8000 [positional crash leak trace-id no-if-match cache put-partial no-details first-only no-body-limit both-credentials]`; with `API_STANDARDS_SESSION_COOKIE` or `API_STANDARDS_BEARER_TOKEN` set it answers `401` to any other value.

## The probe

The runtime stage gates ten rules on a running instance; a probe shows a person everything a running API answers, from scenarios written for one service:

1. Copy `examples/probe_example.py`, a worked example for one service, and change the scenarios for yours. It uses `scripts/probe_lib.py`, which records requests and responses and applies the checks that hold for any response (status, headers, envelope, error shape, formats).
2. Run the probe against a **local, disposable** instance with test data: it sends invalid and hostile requests on purpose. Save the result as `api-standards/out/probe-result.json`. One probe per module is fine: `Probe.save(path, append=True)` adds to the same file.
3. Run `local_check.py`: each module page now shows, per API, the calls the probe made and what came back.

The runtime stage needs a session to get past `401`: a test cookie in `runtime.cookie_env`, or, for an API its clients reach with a bearer token (`HDR-003`), a test token in `runtime.bearer_env`. Both variables are read whatever `runtime.auth` says, so unset the one you do not mean to send. With `runtime.start_command` the instance only exists during the check, so `runtime.login_command` logs in once it answers and prints the session. A run may hold both, each in its own variable. Every request carries one credential: the scheme the operation's `security` accepts, and the one `runtime.auth` names when the operation accepts both or the spec does not say. `runtime.login_command` prints the credential of `runtime.auth`; the other comes from its variable. An operation that accepts only a scheme the run has no credential for is probed without a session, answers `401` and is reported as not reached (`ENG-001`); when the run holds the other credential, a note names those operations. A token issuer (`x-token-issuer: true`) is never sent the cookie.

To run the probes with the check, in one command, set `runtime.probe_command` (see `docs/api-standards.config.example.yaml`). When the runtime stage runs (`runtime.base_url` or `--runtime-url`), `local_check.py` runs the command while the instance is up, after the stage's own requests, and passes `API_STANDARDS_BASE_URL`, `API_STANDARDS_ORIGIN` and `API_STANDARDS_PROBE_OUT`. The summary gets a `probes` line; the exit code stays the gate's. CI does not run the probes: they need test accounts and change data, and they are written per service, so they are a view, not the gate.

![A module page: totals, what to fix with hints, and each API's checks](images/runtime-report-module.png)

`scripts/runtime_report.py --probe probe-result.json --spec <spec>` builds the same module pages on their own (no check run), in English or with `--lang vi` in Vietnamese. The probe is not a gate, and it has been tried on one backend so far.

## Waivers (Group 2)

A Group 2 finding passes only with a waiver in `api-standards/waivers.yaml` (template: [docs/waivers.example.yaml](waivers.example.yaml)) with `id`, `rule`, `target`, `reason`, `compensating`, `approved_by`, `created` and `expires`. One book serves both tiers: the conventions rules here and the framework's Group 2 criteria (`API-xx`). A waiver lasts at most 14 days from `created`, which is dated the day of the approval in the approver's time zone: a date up to one day after today (UTC) is accepted for time zones ahead of UTC, and a later date fails with "more than one day after today"; it names a compensating control, and past `expires` the finding fails again. The `target` is `<spec name>:<path in the spec>` (for example `api:paths./v1/tenant-settings.put`), `src:<file>` or an action id, matched as a prefix on whole segments. Group 1 and `ENG-*` codes are never waived. CODEOWNERS makes a backend lead approve every change to the book. **An AI does not add waivers: it asks the user.**

Up to `v1.3.0`, tier 1 used a separate register, `api/exceptions.yaml`, with a `review_date` and no time limit. It is no longer read: an entry left there fails the gate (exit 2) until it is moved to the waiver book.

## Project rules

A service that already has its own API standard can add it to the conventions as a third rule book, `policy: project` (design: [docs/design.md](design.md), section 11). Project rules only add or tighten: they never replace, relax or turn off a rule of `docs/rules.md`, and when the two differ, `rules.md` wins.

Every file that can turn a project rule off lives in **one directory**, `project_rules.dir` (e.g. `standards/project/`), which CODEOWNERS protects as a whole.

| File in the service | Template | Role |
|---|---|---|
| `project_rules` in `api-standards/config.yaml` | [config example](api-standards.config.example.yaml) | `prefix` (three capital letters, e.g. `ACM`), `dir`, the paths below, optional `checks` |
| `doc`, e.g. `standards/project/rules.md` | [docs/project-rules.example.md](project-rules.example.md) | Rule text, one heading per code (`ACM-001`); the AI reads it with `rules.md` |
| `registry`, e.g. `standards/project/registry.yaml` | [docs/project-registry.example.yaml](project-registry.example.yaml) | Group, scan and title per code; Spectral ids |
| `spectral_ruleset` (optional) | [docs/project.spectral.example.yaml](project.spectral.example.yaml) | Spec rules (YAML or JSON), run on every spec in stage `project.spec`; custom functions and local `extends` inside `dir` |
| `sample` (with `spectral_ruleset`) | a copy of [examples/orders.openapi.yaml](../examples/orders.openapi.yaml) | The witness: a spec that passes both tier 1 and the project ruleset. If it fails, `ENG-004`, exit 2: the two rule books may contradict each other |
| `bad_sample`, `bad_expected` (with `spectral_ruleset`) | [docs/project-bad.expected-rules.example.txt](project-bad.expected-rules.example.txt) | The canary: the project ruleset must report on `bad_sample` exactly the codes in `bad_expected`, every Group 1 rule of the ruleset among them; otherwise `ENG-001` |
| `checks` (optional) | in the config example | Commands in any language, one stage `project.<name>` each; each prints `[{"rule", "target", "location", "message"}]` (`[]` when clean) and exits 0 or 1. `canary` runs the same check on a known-bad fixture and must report each Group 1 rule of the check; `files` lists the scripts it runs, inside `dir` |

- Project findings go through the same gate: Group 1 fails, Group 2 needs a waiver in the same waiver book, Group 3 is printed. Every project stage is required: one that did not run fails.
- A Group 1 project rule must have a machine check shown to fire (listed in `bad_expected`, or covered by a check with a `canary`); otherwise make it Group 2.
- The check stops with exit 2 when the prefix is taken by api-standards, a path is outside `dir`, the rule text and the registry list different codes, or a check reports a code it does not list.
- `local_check.py` prints a `project rules` line; the report lists the project rules marked `AI` or `CI + AI` for the independent review, which grades them as one more chapter.
- `sync_copies.py --write` gives `dir` an owner in CODEOWNERS (the backend leads); `check.py` fails (`ENG-003`) when it has none.
- Not covered: code outside `dir` that a check script imports or calls. The canaries catch a rule that stops firing on its fixture, not a change that skips only real code.

## Managed copies

A service keeps copies of a few files from this repo. `scripts/sync_copies.py --write` creates and updates them; `--check` (stage `base.copies`) fails when one drifted from the version the service uses.

| Copy in the service | Source here | How it is kept in step |
|---|---|---|
| `api-standards/common.yaml` | `schemas/v1/common.yaml` | Identical (GEN-002) |
| `AGENTS.md` (or `CLAUDE.md`) | `AGENTS.md` | Managed block: identical between the begin and end markers; anything outside is the project's own |
| `.github/pull_request_template.md` | `docs/pull_request_template.md` | Managed block; links point to the service's `standards_repo` at its version |
| `.github/CODEOWNERS` | `docs/CODEOWNERS.example` | Every protected path, every spec and the project rules directory in the config, is listed with an owner; the owners are the project's own. New lines name the account of the service's `origin` remote; without one they stay `@my-org/...` for a person to replace |

The shared error codes are not copied: `check_error_codes.py` reads them from this repo.

## CI (hard gate)

| File | Role |
|---|---|
| `.github/workflows/api-checks.yml` | Reusable workflow that a service repo calls (template: [docs/service-ci.example.yml](service-ci.example.yml)) |
| `.github/workflows/self-test.yml` | Tests this project itself |

The workflow has two jobs and runs the same commands as a developer machine, so CI and a local run give the same verdict:

| Job | Runs | Covers |
|---|---|---|
| `contract` | `scripts/check.py --config <config_path>` | GEN-001, GEN-002, Spectral rules, managed copies, error codes (ERR-002, ERR-003 against the base branch), Group 2 waivers; with `ontology` in the config, stage `base.generate`; with `runtime` in the config, the runtime stage (the optional secret `runtime_session_cookie` becomes `API_STANDARDS_SESSION_COOKIE`) |
| `migrations` | `scripts/check_migrations.py` | REL-002 |

Its inputs are `standards_repo`, `standards_ref` (must equal `standards_version` in the config), `config_path` and `migrations_dir`. The specs, paths and base branch come from the service's config, not from the workflow. Exit 1 (violations) and exit 2 (the check could not run) both fail the job.

CI blocks merges only when the jobs are set as **required checks** in branch protection (applied to admins too). `self-test.yml` runs on every pull request and push to `main` of this repo; `api-checks.yml` has not yet been called from a service repo.

## Versioning and release

- `VERSION` is the release version. `.claude-plugin/plugin.json` `version` must equal it, and the release tag `vX.Y.Z` must equal it (tests enforce both).
- A service pins the version in `standards_version`, and its CI checks out api-standards at the same tag. Bump it together with `sync_copies.py --write`.
- Plugin users update with `claude plugin marketplace update api-standards`, then `claude plugin update api-standards@api-standards`. Claude Code offers updates only when `version` in `plugin.json` changes.
- Released error codes are never removed and never change meaning (ERR-003).

## Not checked automatically

A passing machine check is **not** a claim that the API is compliant. These are left to the probe, to AI review and to people:

- Rules marked `Scan: AI`: all are Group 2 or 3 now (`GEN-003`, `REL-001`, `REL-007` moved to Group 2 on 2026-12-11 because no machine can check them).
- Handler code: nothing in the gate reads it. The runtime stage sees what the running instance answers to the requests it generates, not every code path.
- The service's own tests: run them in the service's CI.
- Runtime behaviour: cookie attributes, the `Origin` check, transactions, auditing, per-object authorization, tenant isolation, the acting user, sensitive data.
- Without a running instance (`runtime` line `NOT RUN`): `RES-006`, `RES-007`, `STS-003`, `ERR-004`, `ERR-005`, `ERR-006`, `HDR-006`, and the runtime half of `HDR-003`, `HDR-005` and `MTH-005`. With one, `STS-003` for a body ID of another tenant or a deleted object (needs test data of two tenants), and leaks on error paths the probes do not reach.

Under the framework, tier 2 is meant to cover most of the rest: comparing routes with the ontology at startup, validating responses, tenant and authorization tests. None of that is in this repo, and none of it exists yet.

## Place in the ontology framework

APIs are built from an ontology, as set out in the "API criteria control framework" document ([framework.md](framework.md), criteria `API-01` to `API-32`). The conventions and their checks are **tier 1** of that model; the framework is **tier 2**.

| | Tier 1: this repo | Tier 2: the framework |
|---|---|---|
| Answers | What the API looks like on the wire: URLs, data formats, envelope, errors, pagination, headers | What the API does: who may call it, which data it may expose, audit, limits, performance |
| Needs the ontology | No | Yes |
| Depends on the backend language | No (checks the spec and HTTP) | Yes (Semgrep, router guard, `RequestContext`) |
| Shared | `rules/registry.yaml` and `scripts/gate.py` give one verdict for both tiers; tier 2 writes `findings/framework.*.jsonl` | |

Dependencies go one way: the tier 2 generator produces specs that follow tier 1 (`$ref` to `common.yaml`, errors from the catalog). Tier 1 knows nothing of the ontology, so it also checks code that is not generated yet. A spec from the generator that fails tier 1 means the generator is wrong. Each rule belongs to one tier only; which framework criterion maps to which rule here is in [docs/design.md](design.md), section 5.
