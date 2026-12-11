---
name: check
description: Run the api-standards checks on the current repo (spec, error codes, migrations) and report the result faithfully. Use to verify an API change.
argument-hint: "[--spec path/to/openapi.yaml]"
---

# Run the api-standards checks

Run from the root of the service repo:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_check.py" $ARGUMENTS
```

Read the summary at the end of the output and report it as it is:

- **Exit 0 / `PASS`**: every step that ran passed. Still list any `NOT RUN` or `N/A` line; those steps did not check anything.
- **Exit 1 / `FAIL`**: list each failing rule with its code (for example `URL-003`), the location, and the link the tool prints. Fix the spec or code, never the rules, the shared schema or the tool, then run it again.
- **Exit 2 / `INCOMPLETE` or `ERROR`**: a step could not run (bad config, tool error, wrong version). This is not a pass. Say which step and why, and what the user must install or fix.

Every run writes a report to the repo: `.api-standards/report.html` for the user (a self-contained page for a browser) and `.api-standards/report.json` for you to read (same content): the result, `fix_list` (the violations grouped by rule, each with how to fix it and a `decision` flag for the ones that are a team's choice, not a mechanical edit), what was not checked, and a checklist of what must be reviewed by hand. Read the JSON, summarise it for the user in a few lines (what to fix first, and which items need a decision from them), and give the path of the HTML page; do not paste the whole file. Pass `--no-report` only if the user asks.

The `runtime` line covers `RES-006`, `STS-003`, `ERR-004` and `ERR-005` on a running instance: it runs only with `--runtime-url <url of a local, disposable instance>` or `runtime.base_url` in the config, and `NOT RUN` means those rules were not checked. A runtime `ERROR` that says RES-006 could not be checked means the probes stopped before the body was read: the run needs a session (`runtime.cookie_env`) or IDs that exist (`runtime.path_params`).

Handler code, rules marked `Scan: AI` and runtime behaviour (cookie attributes, `Origin` check, transactions, audit, per-object authorization) are not covered by this command. Say so; the `review` skill (an independent agent) grades them.
