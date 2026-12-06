---
name: check
description: Run the api-standards checks on the current repo (spec, ast-grep, error codes, migrations, tests, contract) and report the result faithfully. Use to verify an API change.
argument-hint: "[--spec path/to/openapi.yaml] [--url http://localhost:8080]"
---

# Run the api-standards checks

Run from the root of the service repo:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_check.py" $ARGUMENTS
```

Read the summary at the end of the output and report it as it is:

- **Exit 0 / `PASS`**: every step that ran passed. Still list any `NOT RUN` or `N/A` line; those steps did not check anything.
- **Exit 1 / `FAIL`**: list each failing rule with its code (for example `URL-003`), the location, and the link the tool prints. Fix the spec or code, never the rules, the shared schema or the tool, then run it again.
- **Exit 2 / `INCOMPLETE` or `ERROR`**: a step could not run (missing tool, bad config, wrong version). This is not a pass. Say which step and why, and what the user must install or fix.

Every run writes a report to the repo: `.api-standards/report.html` for the user (a self-contained page for a browser) and `.api-standards/report.json` for you to read (same content): the result, `fix_list` (the violations grouped by rule, each with how to fix it and a `decision` flag for the ones that are a team's choice, not a mechanical edit), what was not checked, and a checklist of what must be reviewed by hand. Read the JSON, summarise it for the user in a few lines (what to fix first, and which items need a decision from them), and give the path of the HTML page; do not paste the whole file. Pass `--no-report` only if the user asks.

Rules marked `Scan: AI` and runtime behaviour (cookie attributes, `Origin` check, transactions, audit, per-object authorization) are not covered by this command. Say so; the `api-workflow` skill covers them.
