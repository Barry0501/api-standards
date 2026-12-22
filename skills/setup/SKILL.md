---
name: setup
description: Set up the current repo to follow the api-standards API conventions (config, error catalog, shared schema, AGENTS.md, PR template, CODEOWNERS, CLAUDE.md block, optional CI). Run once per service repo.
disable-model-invocation: true
argument-hint: "[multi|single] [--ci]"
---

# Set up api-standards in this repo

Paths here are those of a service with `api-standards/`. In a service set up before that folder (it has `api-standards.config.yaml` at its root, or its files at the old places), use `.api-standards/` for `api-standards/out/`, `standards/` for the waiver book, and `api/common.yaml`, `errors/catalog.yaml` and `api-standards.config.yaml` for the other files; do not create `api-standards/` there.

Run this once in the root of a service repo. It is safe to run again: it never overwrites an existing file.

1. Make sure the working directory is the root of the service repo (the folder that holds, or will hold, `api/` and `src/`). If it is not, say so and stop.
2. Decide two things. If `$ARGUMENTS` already answers them, use that; otherwise ask the user with one question each:
   - **tenancy**: `multi` (every business table has `tenant_id`, taken only from the session) or `single` (one organization). Never guess it.
   - **CI**: whether to also create `.github/workflows/api-standards.yml` (`--ci`).
3. Run, from the repo root (it also adds `findings/` and `api-standards/out/`, where the checks write their output and report, to `.gitignore`):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/init.py" --tenancy <multi|single> [--ci]
   ```

4. Report what the command created and what it skipped. Then list what is left for the user, exactly as the command printed it:
   - `.github/CODEOWNERS` has owners to replace (`@<account>/backend-leads`, `@<account>/client-reps`, or `@my-org/...` when the service has no remote). Ask who the real owners are before changing them; do not invent them.
   - `api-standards/errors.yaml` is empty until the service defines business error codes.
   - With `--ci`: the secret `API_STANDARDS_TOKEN` and the branch-protection required checks, which only the user can set on GitHub.
   - Route coverage: when the command names a route recipe (`examples/routes/` in api-standards), offer to apply it. On a yes: copy the recipe where it says; for Go, fill `buildRouter` by reading how `main` registers routes (zero-value deps, every feature flag on) and add a test that fails when a `Register*`-style function is not called by it; run the command and compare its count with the routes you can see in the code; then add `service.routes_command` (and `service.infra_routes` for health, metrics and protocol endpoints, named to the user) to the config. Follow `examples/routes/README.md`. A first run with coverage on usually reports many routes missing from the spec: that is the finding, not a recipe bug.
5. Do not edit the managed block of `AGENTS.md`, `api-standards/common.yaml` or the config to make anything pass. Adding `routes_command` only adds a check, so it is allowed.
6. Suggest the next step: change the ontology and run the generator, or, for an API not generated from it, write the OpenAPI spec first (the `api-workflow` skill covers both). Tell the user the repo needs at least one commit on its base branch (`main` by default, see `base_branch` in the config): without it the full check stops with exit 2 because it compares error codes with that branch.

If the command exits non-zero, show its output and stop; do not work around it by writing the files by hand.
