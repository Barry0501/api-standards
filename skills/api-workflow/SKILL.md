---
name: api-workflow
description: Use in a repo set up for api-standards (it has api-standards/config.yaml or api-standards.config.yaml), or when the user asks for api-standards, whenever you write, change or review a REST API - endpoints, routes, handlers, OpenAPI specs, request or response shapes, status codes, pagination, error codes, headers, auth or session handling. Enforces the api-standards conventions - read the rules, change the ontology (or, for APIs not generated from it, write the spec first), run the checks, have a separate agent review what machines cannot check, report honestly.
---

# API workflow (api-standards)

Paths here are those of a service with `api-standards/`. In a service set up before that folder (it has `api-standards.config.yaml` at its root, or its files at the old places), use `.api-standards/` for `api-standards/out/`, `standards/` for the waiver book, and `api/common.yaml`, `errors/catalog.yaml` and `api-standards.config.yaml` for the other files; do not create `api-standards/` there.

Do every step. Skip none, even for a small change.

If the repo has neither `api-standards/config.yaml` nor `api-standards.config.yaml` (set up before that folder), it has not been set up. If the user asked for api-standards, tell them to run `/api-standards:setup` first, and stop. Otherwise this skill does not apply: say so in one sentence that names `/api-standards:setup`, then do the task without the steps below.

APIs are built from an ontology (the API criteria control framework, tier 2). These conventions are tier 1: what every API looks like on the wire, whether the framework's generator, an AI or a person wrote it.

1. **Read all of `${CLAUDE_PLUGIN_ROOT}/docs/rules.md` before writing.** The summary in the repo's `AGENTS.md` is no substitute; when the two differ, `rules.md` is right. Treat `SHOULD` as mandatory: to do otherwise, ask the user first. Never add a waiver yourself.
   If the service's config has `project_rules`, also read all of its `doc`: the service's own rules, added to the conventions and checked by the same command. Follow both. If a project rule seems to contradict `rules.md`, `rules.md` wins: tell the user, do not resolve it yourself.
2. **Make the change on the right path.** If you cannot tell which path applies, ask the user.
   - **Generated** (the module is described in the ontology and the service uses the framework's generator): first use the `query-first` skill, then change the ontology, then run `python3 "${CLAUDE_PLUGIN_ROOT}/generator/generate.py" --service .` and commit what it writes; with `ontology` in the config, stage `base.generate` of the full check fails (`GEN-001`) on a hand edit or a stale file. Do not hand-edit what it generates (spec, DTOs, routes, error responses); write by hand only what it leaves to you, such as business logic in handlers.
   - **Hand-written** (no ontology for this module yet, old code, an external integration API): write the OpenAPI 3.1 spec first, code second. Follow the sample `${CLAUDE_PLUGIN_ROOT}/examples/orders.openapi.yaml`. Take shared schemas (`Id`, `Timestamp`, `Money`, `Pagination`, `Error`, ...) by `$ref` from the repo's copy of `common.yaml` (`api-standards/common.yaml`, or `paths.common_schema`); do not redefine them. Shared error codes come from the plugin; this service's own business codes go in `api-standards/errors.yaml` (`paths.catalog`), each starting with the resource name. A `$ref` is relative to the spec: from `api/openapi.yaml`, `../api-standards/common.yaml`.
3. **Run the checks**, then fix in the bounded loop below (use the `check` skill, or run it directly):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_check.py" --spec <path to spec>
   ```

   When the service can run locally with test data, start it and add `--runtime-url http://localhost:<port>` (or ask the user to set `runtime.base_url` and `runtime.start_command` in the service's config, so CI runs it too): the runtime stage then gates `RES-006`, `RES-007`, `STS-003`, `ERR-004`, `ERR-005`, `HDR-003` (both credentials at once), `HDR-005`, `HDR-006`, `MTH-005` and `ERR-006` with requests generated from the spec. Never point it at a shared or production instance: the requests are hostile on purpose. If the runtime line says `NOT RUN`, say so in your report.

   Exit 2 (`INCOMPLETE`) means a step could not run: it is not a pass; tell the user. A `NOT RUN` line must appear in your report. The command writes `api-standards/out/report.json` (and `report.html` for the user); the review in step 4 builds on it. Its `fix_list` has one entry per rule with `kind` (where the fix lands), `how` (what to change), an `example` when there is one, and `decision: true` when the fix is a design choice.

   **The fix loop.** One round is 2 and 3:
   1. Run the check and read `fix_list`. Count the failing places (the sum of `failing`).
   2. Fix every `central` item, then run the check again.
   3. Fix every `local` item (and every `other` item: a project or framework rule), then run the check again.

   At most **3 rounds** in total. Stop earlier when the check exits 0, when only items you may not fix are left, or when a round leaves the number of failing places the same or higher.

   You may not fix, in any round:
   - a `contract` item: the fix changes what existing clients send or receive. **Ask the user.** The one exception is an operation you added yourself in this task, which no client uses yet: fix it as `local`;
   - an item with `decision: true`, whatever its kind: **ask the user**;
   - a `tool` item: the check itself is broken or misconfigured. Tell the user.

   Do not get a finding out of the list any other way: no deleting the operation, field or spec entry it points at, no suppression, no waiver, no change to the config or the check. If a `central` or `local` fix would also change something a `contract` item covers, leave it and ask.

   When the loop ends with findings left, say that it stopped and why, how many rounds you used, and list what is left by rule and kind, with your question for each item that needs the user. **Never call it a pass.** After the user answers, apply only what they approved and run the check again; the rounds already used still count.

   A project rule's violation (a code with the project's prefix) is fixed like any other: in the spec or the code. Never edit anything in `project_rules.dir` (rule text, registry, Spectral ruleset and its functions, samples, check scripts) to pass; `ENG-004` means the project's rules and the conventions contradict each other, which only the user can decide.

   On the generated path, a violation in a generated file is a generator bug: report it to the user with the finding. Do not patch the generated file to pass.
4. **Independent review.** Use the `review` skill: a new agent that did not write the code lists every endpoint you added or changed, grades each one against every chapter of `rules.md`, the "Rules without a code" section and the project's own rules if there are any, and writes `api-standards/out/review.md` and `review.json`. Do not grade your own code. Fix its violations with the loop of step 3 (`central` first, then `local`; `contract` and `decision` items go to the user; rounds count on from step 3, same cap), then run steps 3 and 4 again on what changed.
5. **Report:** the result of the check command, the review's verdict (`PASS`, `FAIL` or `UNCLEAR`) with every cell it could not determine, anything that does not comply, and the paths of `api-standards/out/report.html` and `api-standards/out/review.md`. Run the check again after the review so the report shows it.

Notes:
- Do not edit the conventions, the shared schema, the managed blocks, the service's config or the checking tools to make your spec pass.
- The check command cannot see runtime behaviour. Write tests for it: cookie attributes, the `Origin` check on writes, transactions, auditing, per-object authorization, `tenant_id` taken only from the session.
- Never return database entity structs; always go through a DTO.
