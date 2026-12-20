---
name: onboard
description: Read an existing backend service before setting it up with api-standards - what is missing, an inventory of its routes, specs, tables and error codes, and the questions only its owner can answer. Use to onboard an existing project; init.py (the setup skill) writes the files afterwards.
argument-hint: "[path to the service]"
---

# Onboard an existing service

Read first, ask, then set up. Nothing here changes the service's code, and only `answer` writes a file the service
commits (`api-standards/onboarding.yaml`; in a service set up before the folder, `standards/onboarding.yaml`). For a new, empty service use the `setup` skill instead.

`$ROOT` below is the root of the service repo: `$ARGUMENTS`, else the current directory. Always pass `--root`.

1. **Checklist** (reads only):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/onboard.py" status --root "$ROOT"
   ```

2. **Route command.** The inventory needs a command that prints the routes. If the checklist names a recipe, show the
   user what would be copied and, only on their yes, copy it (`${CLAUDE_PLUGIN_ROOT}/examples/routes/README.md`).
   Without one, go on: the routes are then `NOT RUN`. A command that points outside the service (a trial copy) is not
   recorded: copy the recipe in before the answers are used to set up.
3. **Inventory.** Run it with the command from step 2:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/onboard.py" scan --root "$ROOT" --routes-command "<command>"
   ```

   Report every line as it is. `NOT RUN` is not "none", exit 2 means a source could not be read, and even `READ` is
   what could be read, not proof that it is everything. A route command that fails is fixed or reported, never
   replaced by a list you write from reading the code.
4. **Owner questions.**

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/onboard.py" questions --root "$ROOT"
   ```

   Ask the user each question, with its evidence and its options, in their language. Tell them what `not_read` lists:
   finding no difference there is not the same as the service following the rules. **Never answer one yourself**,
   not even when one choice looks obvious. Write their choices to a file outside the repo, as
   `{"answers": [{"fingerprint": "...", "choice": "id or [ids]"}]}`, then:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/onboard.py" answer --root "$ROOT" --file <answers.json>
   ```

   To change an answer, `questions --all` shows every question with what was answered.

   After a `spec-files` answer, run the scan again: it can raise new questions. Repeat 3 and 4 until none is open.
5. **Set up.** Run the `init.py` command the last step printed, only when the user says to
   (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/init.py" --root "$ROOT"`). It takes tenancy, specs and the rest from the
   answers, and refuses while a question is open: do not work around it.
6. **Modules without a spec** are drafted one at a time with the `draft-spec` skill; a person reviews each draft.

A `rule-conflict` question means the service and the conventions cannot both hold. Say so plainly: it is a decision
for the owners, not something to fix on the way.
