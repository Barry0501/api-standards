# API design conventions

This project holds the REST API conventions, the ontology and their checking tools. Goal: coding agents write APIs that follow a project's conventions and ontology instead of generic defaults ([docs/purpose.md](docs/purpose.md)); every API follows the conventions, whether the ontology generator, an AI or a person wrote it. The conventions are tier 1 of the ontology framework ([docs/design.md](docs/design.md), sections 1–2).

@AGENTS.md

## When writing or changing an API

Do every step; skip none, even for a small change.

1. **Read all of [docs/rules.md](docs/rules.md)** before writing. The summary in `AGENTS.md` is no substitute; when the two differ, `rules.md` is right.
2. **Change the source first, code second.** An API generated from the ontology is changed in the ontology and regenerated; never hand-edit generated files. An API not generated from it (the samples in this repo, old code, integration APIs): write the OpenAPI 3.1 spec first. Follow the sample [examples/orders.openapi.yaml](examples/orders.openapi.yaml). Take shared schemas by `$ref` from `schemas/v1/common.yaml`; do not redefine them. Shared error codes are in `errors/catalog.yaml`.
3. **Run the check**, then fix in the bounded loop below:
   ```bash
   python3 scripts/local_check.py --spec <path to spec>
   python3 scripts/local_check.py --spec <path to spec> --runtime-url http://localhost:8000   # when an instance runs
   ```
   With a running, disposable instance the runtime stage also gates `RES-006`, `RES-007`, `STS-003`, `ERR-004`, `ERR-005`, `HDR-003` (both credentials at once), `HDR-005`, `HDR-006`, `MTH-005` and `ERR-006`; without one its line says `NOT RUN` and step 4 must cover those rules. A demo instance for the samples: `python3 scripts/runtime_canary.py examples/orders.openapi.yaml 8000`.
   Exit 2 (`INCOMPLETE`) means a step could not run: do not treat it as a pass, tell the user. `NOT RUN` lines must also appear in the report. The command writes a report, `.api-standards/report.html` for people and `.api-standards/report.json` for you to read; its `fix_list` says how to fix each violation and gives its `kind`, and its "Independent review" checklist holds everything step 4 grades.

   **The fix loop**, at most **3 rounds**:
   1. Fix every `central` item, then run the check again.
   2. Fix every `local` (and `other`) item, then run the check again.
   3. Never fix a `contract` item or an item with `decision: true` yourself: ask the user. Only a `contract` finding on an operation you added in this task is a `local` edit. A `tool` item means the check is broken: tell the user.

   Stop when it exits 0, when only items for the user are left, when a round does not lower the number of failing places, or after round 3. If findings are left, say the loop stopped, how many rounds it used and what is left by rule and kind. Never call that a pass, and never remove what a finding points at to make it go away.
4. **Independent review** in three steps, following [skills/review/SKILL.md](skills/review/SKILL.md): a new agent that did not write the code lists every endpoint, grades each against every chapter of `rules.md`, and reports. Fix what it finds with the loop of step 3, same order, same cap. It covers what the machine does not check:
   - every rule marked `AI` or `CI + AI`;
   - the rules marked `CI` that the command above does not check: `ERR-003`;
   - the "Rules without a code" section (tenant, acting user, authorization, sensitive data).
5. **Report:** the result of the check command, the review's verdict and the cells it could not determine, and anything that does not comply.

Notes:
- Treat `SHOULD` as mandatory. To do otherwise, ask the user first; do not add waivers yourself.
- An `API-11` finding (a breaking change against the merge base) is a decision for the user: keep the old version running and add the change under a new major version, or ask for an approval in `api-standards/breaking-changes.yaml` (`standards/breaking-changes.yaml` in a service set up before that folder). Never write an approval yourself, and never remove the operation or field it points at.
- Do not edit the conventions, the shared schemas or the checking tools to make your spec pass.
- The check command cannot see all runtime behaviour. Review runtime behaviour (cookie, `Origin`, transactions, auditing, authorization) yourself and write tests for it.

In this project the paths are `schemas/v1/common.yaml` and `scripts/check.py`. The paths in `AGENTS.md` (`api-standards/...`, `<api-standards>/...`) apply to a service repo.
