---
name: runtime-report
description: Run a probe against a running local copy of the API and build the runtime report (an HTML page with an overview and one page per module). Use when the user asks to run the report, probe the API, or check the running API against the conventions.
argument-hint: "[--lang vi] [--spec path/to/openapi.yaml]"
---

# Runtime report

Paths here are those of a service with `api-standards/`. In a service set up before that folder (it has `api-standards.config.yaml` at its root, or its files at the old places), use `.api-standards/` for `api-standards/out/`, `standards/` for the waiver book, and `api/common.yaml`, `errors/catalog.yaml` and `api-standards.config.yaml` for the other files; do not create `api-standards/` there.

The report joins two things: what a **probe** saw when it called the running API, and what the spec check found in the
OpenAPI file. It shows an overview first (totals, one row per module, a rule-by-module map, what to fix), then one page
per module (OpenAPI tag) with every API: the checks that passed or failed, where it went wrong, and each request and
response.

## Language

**English (`en`) unless the user asks for another language.** Do not pick the language from the language the user writes
to you in. `--lang vi` gives Vietnamese. Texts that come from the OpenAPI file (tag descriptions) and from the probe
(details of a failed check) are shown as they were written.

## Safety first

A probe sends invalid and hostile requests on purpose and creates test data and test accounts. Run it only against a
**local or disposable** instance (a throwaway database). Never against production, staging or a shared database. If the
only instance you can find is one of those, stop and ask. Keep passwords out of command lines and out of the chat: put
a test password in a file made for this run and pass `--password-file`.

## Steps

1. **Find or start a disposable instance** of the service with its own empty database. Use the project's own way to run
   it (its Makefile, compose file or README). Note the host, port, base path (for example `/api/v1`), the browser
   `Origin` the service allows on writes, and a test account.
2. **Find the probe of this service.** If the repo already has one, use it. If not, write one: copy
   `${CLAUDE_PLUGIN_ROOT}/examples/probe_example.py` and adapt its scenarios to the service. It is built on
   `${CLAUDE_PLUGIN_ROOT}/scripts/probe_lib.py`, which records every request and response and applies the checks that
   hold for any response. Keep the structure: anonymous calls, login, every list, every write with hostile bodies
   (array or string where an object is documented), a second role for the endpoints the first role may not write, and
   the headers (`Origin`, `If-Match`, `Idempotency-Key`). Cover every module of the spec; an API the probe never calls
   shows up as "not tested".
3. **Run the probe**, then build the report:

   ```bash
   python3 <probe> --port <port> --base <base path> --origin <origin> --user <user> --password-file <file> --out api-standards/out/probe-result.json
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/local_check.py"
   ```

   The check report (`api-standards/out/report.html`) picks up `probe-result.json` and shows, on each module page, what
   every API answered, next to the check and the independent review. The probe never changes the exit code.
   Only when asked for the probe alone, or in Vietnamese: `scripts/runtime_report.py --probe api-standards/out/probe-result.json
   --spec <spec> [--lang vi]` builds the same module pages without a check run (add `--config <file>` to give its spec
   check the service's config).

   If the config has `runtime.probe_command` and `runtime.base_url` (or `--runtime-url` is given), `local_check.py`
   runs the probes itself while the instance is up, with `API_STANDARDS_BASE_URL`, `API_STANDARDS_ORIGIN` and
   `API_STANDARDS_PROBE_OUT` set; its summary has a `probes` line. Probes of several modules write to one file with
   `Probe.save(path, append=True)`.
4. **Stop and remove** the instance and its database when done.
5. **Report back** in a few lines: the path of `api-standards/out/report.html`, the totals (APIs passed, to review, failed, not tested),
   the rules that failed at runtime, the spec findings, and which APIs were not tested and why.

## Say plainly

- A probe sees behaviour from outside. It does not read the code and cannot check transactions, the audit trail, tenant
  isolation, timeouts or DTOs. The report lists these as not checked: repeat that, do not call the API compliant.
- "Suspected" cases (for example a field named `total` that may be a count, not money) need a person to decide. Do not
  count them as failures or as passes.
- "Could not test" cases (permission is checked before the body is read, so a hostile body was never looked at) prove
  nothing about the body. Say which role would be needed to test them.
- Do not change the rules, the shared schemas or the checking tools to make a report look better.
