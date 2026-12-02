# Install into a project

These are templates. Nothing is active until you copy them.
If the project already has a file listed here, merge by hand; do not overwrite it.

1. Copy the whole `standard/` folder to the project root. Checking a project needs nothing
   else; the standard's own quote tests also need the `_evidence` folders.
2. Copy `api-check.example.json` to `.api-check.json` and set the OpenAPI path.
3. Existing API: record known violations once, then review the file.
   `python3 standard/checks/api_check.py --spec <spec> --write-baseline .api-baseline.json`
   New API: remove the `baseline` line from `.api-check.json`.
   Approved exceptions go in `.api-exceptions.yaml`, and `.api-check.json` gets
   `"exceptions": ".api-exceptions.yaml"`. Protect that file with CODEOWNERS. Each entry:
   `{rule: ERR-001, where: "POST /oauth/token -> 400", reason: "...", approved_by: "..."}`.
   The checker cannot verify who approved an entry.
   Black-box cases: start from `standard/fixtures/blackbox-example.yaml`, save as `api-cases.yaml`.
   Locally, start the API with the latest code on localhost with test data, and set the variables
   the cases use (such as `API_BASE_URL`) in the environment the AI tool is started from.
   Without a black-box setup the result is CANNOT VERIFY, so the hook does not pass.
4. Add `AGENTS.snippet.txt` to `AGENTS.md`.
5. Claude Code: make sure `CLAUDE.md` contains the line `@AGENTS.md`, and merge
   `claude-settings.json` into `.claude/settings.json`.
6. Cursor: copy `cursor-hooks.json` to `.cursor/hooks.json` and
   `cursor-api-rules.mdc` to `.cursor/rules/api-rules.mdc`.
7. CI: see `github-actions.yml`.

## What each layer can and cannot do
| Layer | Limit |
|---|---|
| Instructions | The agent can ignore them |
| Stop hook | Claude Code: blocks once, then only warns. Cursor: sends a follow-up, at most 3 times |
| Deny rules (Claude Code) | Not a security boundary: a script run through Bash can still write. No Cursor equivalent is set up |
| CI required check | The gate, if branch protection and CODEOWNERS protect the workflow |

- The local hook runs black-box cases against localhost only. It cannot tell whether the running server
  has the latest code: restart or reload it first. If the server is down, the check does not pass.
- Black-box cases send real requests, including writes. Use a disposable local database.
- The CI template needs a project-specific step that starts and seeds the API.
- If the OpenAPI file is generated from code, the hook sees the last generated file.
- A baseline entry matches rule, location and message. A new violation identical to a
  listed one at the same location is also ignored. After `--write-baseline` a person must fill in
  `approved_by`, `reason` and `expires` (YYYY-MM-DD); without them, or after that date, the check cannot pass.
- The hook runs at the end of every agent turn, also when no API file changed.

Formats follow https://code.claude.com/docs/en/hooks.md, https://code.claude.com/docs/en/permissions.md
and https://cursor.com/docs/hooks, looked up on 2026-11-30 through research agents. The Cursor
stop-event fields came from a summarized part of that page. Neither integration has been tried
in a live session.
