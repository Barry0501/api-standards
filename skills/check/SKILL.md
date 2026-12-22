---
name: check
description: Run the api-standards checks on the current repo (spec, error codes, migrations) and report the result faithfully. Use to verify an API change.
argument-hint: "[--spec path/to/openapi.yaml]"
---

# Run the api-standards checks

Paths here are those of a service with `api-standards/`. In a service set up before that folder (it has `api-standards.config.yaml` at its root, or its files at the old places), use `.api-standards/` for `api-standards/out/`, `standards/` for the waiver book, and `api/common.yaml`, `errors/catalog.yaml` and `api-standards.config.yaml` for the other files; do not create `api-standards/` there.

Run from the root of the service repo:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_check.py" $ARGUMENTS
```

Read the summary at the end of the output and report it as it is:

- **Exit 0 / `PASS`**: every step that ran passed. Still list any `NOT RUN` or `N/A` line; those steps did not check anything.
- **Exit 1 / `FAIL`**: list each failing rule with its code (for example `URL-003`), the location, and the link the tool prints. Fix the spec or code, never the rules, the shared schema or the tool, with the fix loop in step 3 of the `api-workflow` skill (`central`, then `local`, at most 3 rounds; `contract` and `decision` items go to the user).
- **Exit 2 / `INCOMPLETE` or `ERROR`**: a step could not run (bad config, tool error, wrong version). This is not a pass. Say which step and why, and what the user must install or fix.

Every run writes a report to the repo: `api-standards/out/report.html` for the user (a self-contained page for a browser) and `api-standards/out/report.json` for you to read (same content): the result, `fix_list` (the violations grouped by rule, each with how to fix it and a `decision` flag for the ones that are a team's choice, not a mechanical edit), what was not checked, and a checklist of what must be reviewed by hand. Read the JSON, summarise it for the user in a few lines (what to fix first, and which items need a decision from them), and give the path of the HTML page; do not paste the whole file. Pass `--no-report` only if the user asks.

When the config has `ontology`, stage `base.generate` also runs: an `ONT-xxx` finding is fixed in the ontology file, and a `GEN-001` on a generated spec by running `generator/generate.py --service .` again, never by editing the spec.

When the config has `project_rules`, a `project rules` line shows the service's own rules (stages `project.*`): its Spectral ruleset, the witness sample, the canaries (a known-bad sample and fixture on which each Group 1 rule must fire; `ENG-001` when one no longer does) and its check commands. A code with the project's prefix is a project rule; its text is in `project_rules.doc`. `ENG-004` means the witness sample does not pass both the conventions and the project rules: the two rule books may contradict each other. That is a decision for the user, never a reason to edit anything in `project_rules.dir`.

The `runtime` line covers `RES-006`, `RES-007`, `STS-003`, `ERR-004`, `ERR-005`, `HDR-003` (both credentials at once), `HDR-005`, `HDR-006`, `MTH-005` and `ERR-006` on a running instance: it runs only with `--runtime-url <url of a local, disposable instance>` or `runtime.base_url` in the config, and `NOT RUN` means those rules were not checked. A runtime `ERROR` that says RES-006, RES-007, HDR-003, HDR-005 or MTH-005 could not be checked means the probes stopped before the rule could show: the run needs a session (`runtime.cookie_env`; for a bearer-token service `runtime.auth: bearer` with `runtime.bearer_env`; or `runtime.login_command`) or IDs that exist (`runtime.path_params`).

Handler code, rules marked `Scan: AI` and runtime behaviour (cookie attributes, `Origin` check, transactions, audit, per-object authorization) are not covered by this command. Say so; the `review` skill (an independent agent) grades them.
