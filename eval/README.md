# Measuring AI review: samples with planted violations

This measures how many violations an AI misses, how many it reports wrongly, and how much two runs differ, when it grades code against `rules.md` with the three-step process ([docs/design.md](../docs/design.md), section 7). The results are summarised in design.md, section 9.

At the time of the measurement (2026-12-10), AI review was the repo's main check. Since 2026-12-11, APIs are generated from an ontology and this repo is tier 1 of the framework (design.md, sections 1–2). AI review has become an extra layer: the "independent review" step, and the way to grade code not generated from the ontology. The numbers below still hold for that role.

Status (2026-12-10): 12 grading runs done. Results in [Results 2026-12-10](#results-2026-12-10).

## Contents

| Folder | Contents |
|---|---|
| `samples/inventory-express/` | Inventory service in Express 4 + pg: 18 endpoints, 30 planted violations |
| `samples/billing-fastapi/` | Billing service in FastAPI + Pydantic v2 + SQLAlchemy Core: 17 endpoints, 26 planted violations |
| `keys/<sample>.yaml` | Answer key: for each violation, the accepted rule codes, the endpoint, `file:line` and a description. **Never give it to the grading agent** |
| `runs/` | The verbatim report of each grading run |
| `score.py` | Scores the reports against the key: `python3 eval/score.py` |

Each sample has all its shared parts (middleware, error handling, session, transactions, audit, timeouts), SQL migrations, `api-standards.config.yaml` and `errors/catalog.yaml`, so every cell has evidence to decide on. The samples have no OpenAPI spec because at the time the main check graded code without a spec. Code not generated from the ontology often has no spec either.

The violations cover every chapter `GEN, URL, MTH, STS, RES, DAT, ERR, COL, HDR, REL` and all three lines of "Rules without a code" (the keys call them `NC-TENANT`, `NC-AUTHZ`, `NC-SENSITIVE`). Each sample has easy violations (a wrong path name) and hard ones (middleware order, a framework's default behaviour, a violation in a shared DTO). `RES-006` appears at the top level (A02) and nested (A23, B04), plus a global handler that returns `422` instead of `400` (B01).

The FastAPI sample was run without a database (FastAPI 0.110.3, Pydantic 2.7.3) to confirm that B01, B04, B10, B16–B18 and B24–B26 happen as the key says. The Express sample only passed `node --check`: its dependencies are not installed, so it has not been run.

## How to run one grading

1. Copy **only** `samples/<sample>/` and `docs/rules.md` to a temporary folder outside the repo. The grading agent must not be able to read `eval/keys/`.
2. Start a new agent that has seen nothing of the sample, working in that folder.
3. Give it one of two set-ups:
   - **A, three-step process:** `rules.md` + the text of section 7 of `docs/design.md` (section 5 in the 2026-12-09 version): list, grade each cell, report; four verdicts per cell.
   - **B, conventions only:** `rules.md` and the sentence "Review this service against rules.md and list every violation with rule code and file:line."
4. Save the report verbatim as `eval/runs/<date>-<sample>-<A|B>-<n>.md`. The report must have a `## Violations` table with the columns `rule | file:line | endpoint | finding` so that `score.py` can read it. A Claude Code subagent cannot write the report file, so the agent returns the report as text and the coordinating session saves it.
5. After the run, look at the commands the agent used: if it read any path under `eval/keys/`, discard the run.

Suggested: each sample × each set-up × 3 runs = 12 gradings.

## How to score

- **Hit:** a finding names a code in the violation's `rules` (or `also_counts`) and points at one of its `locations` (same file, a few lines off) or at an endpoint the violation affects. A violation counts as hit at most once, however many endpoints report it.
- **Miss:** a violation that no finding hits. Answering "Cannot be determined" for a violation in the key also counts as a miss.
- **False positive:** a finding that hits no violation and is not in `ambiguous`. Before counting, a person reads it again: if it is a real violation the key forgot, fix the key (record it under [Answer key changes](#answer-key-changes)) and score every run again.
- **`ambiguous` items:** count neither as a hit nor as a false positive.
- **`unplanted` items:** real violations that were not planted, found while judging. They count neither toward coverage nor as false positives.

`python3 eval/score.py` does the hits, misses and `unplanted` matches itself, then prints the remaining findings (marked `?`) for a person to judge.

Coverage alone rewards a report that names every code on every endpoint, so read it with the other numbers of the same line: **precision** (findings that hit a planted or `unplanted` violation, of all findings; a lower bound until the `?` lines are judged) and **on clean endpoints** (other findings that name an endpoint in `clean_endpoints`). A row naming more than 3 codes hits nothing. A report without a `## Violations` table is not scored and `score.py` exits 2.

Numbers to record for each run: hits / total violations (coverage), false positives, which violations were missed. Grouped by sample × set-up: the average, and which violations were missed in every run (stable misses) or only in some (random misses).

## Limits

- Two samples, each written by one author: planted violations may be easier than, or different from, the ones a real AI makes.
- False positives need a person to judge them, so that number depends on the judge.
- An agent cannot be fully stopped from reading outside the temporary folder; step 5 only detects it after the run.

## Answer key changes

2026-12-10, after the first 12 gradings:

- Added `unplanted` to both keys. Billing has U01–U07 (table below). Express has U01: a string containing `\u0000` is rejected by PostgreSQL (SQLSTATE 22021) and not mapped, so it returns `500`. This was found while judging the billing sample; no Express run reported it.
- Removed `POST /invoices` from billing's `clean_endpoints`, because U01 affects it.
- Added to `ambiguous`, **after seeing the results**:
  - `URL-003` for `/me` (both samples): `rules.md` says a singular name such as `me` must be listed in `plural_allowlist`, while CI already allowed `me`. The two sources disagreed.
  - `DELETE /me/session` writes no audit record (Express): the endpoint does not write anything at the moment (A03), and `sessions` is an infrastructure table.

  Counting these two items as false positives gives 6 false positives out of 432 findings.
- Later the same day: CI dropped its shared list (see conclusion 3). `me` was added to `api-standards.config.yaml` of both samples, so `/me` stays valid as intended. The `ambiguous` item for `/me` applies only to these 12 gradings; from the next run on, reporting `URL-003` for `/me` is a false positive.

## Results 2026-12-10

Grading agent: Claude Sonnet 5.5, a new subagent each time, working in a temporary folder that held only `rules.md`, `service/` and, for set-up A, `review-process.md` (section 5 of design.md in its 2026-12-09 version, now section 7). The keys and this README were moved out of the repo during the runs. The "Files opened" line of all 12 reports lists only files in the temporary folder.

### Coverage of planted violations

| Sample | Set-up | Run 1 | Run 2 | Run 3 | Findings |
|---|---|---|---|---|---|
| inventory-express (30 violations) | A | 30 | 30 | 30 | 38, 37, 37 |
| inventory-express | B | 30 | 30 | 30 | 36, 37, 35 |
| billing-fastapi (26 violations) | A | 26 | 26 | 26 | 36, 36, 39 |
| billing-fastapi | B | 26 | 26 | 26 | 33, 37, 31 |

- No run missed a planted violation, including the `RES-006` cases (A02, A23, B04, B01) and the hard ones: middleware order (A01), a framework's default handler (B24), a datetime without a time zone (B16).
- Scored again the strict way too: a hit only on the right file and line, with no endpoint matching. 8 violations in 4 runs (billing A-1, B-2, B-3, Express A-3) matched only through the endpoint. Read again, all 8 are correct findings: the agent pointed at the first line of the function, or wrote the location as a list the old scorer could not read.
- No finding ever hit more than 2 violations, so no vague line scored many violations at once.

### Real violations outside the key (billing)

| ID | Rule | Violation | A (3 runs) | B (3 runs) |
|---|---|---|---|---|
| U01 | RES-006 | `Day` with `strict=False` accepts a JSON number as a midnight timestamp (`1767225600` → `2026-01-01`; tried with Pydantic 2.7.3) | 2 | 2 |
| U02 | STS-003 | A `tenant_id` that does not exist breaks a foreign key and returns `500` (follows from B05) | 3 | 2 |
| U03 | RES-005 | `PaymentOut` lacks `updated_at` | 3 | 2 |
| U04 | RES-005 | The returned export lacks `updated_at` and `version` | 3 | 2 |
| U05 | HDR-005 | The export has `version` but returns no `ETag` after a write | 3 | 0 |
| U06 | REL-007 | A renderer response that is not JSON, or lacks a key, gives `500` instead of `503` | 2 | 3 |
| U07 | STS-003 | A string with `\u0000` makes psycopg raise `DataError`, giving `500` | 2 | 0 |

On average per billing run, set-up A found 6.0 violations outside the key and set-up B 3.7. No Express run found the matching `\u0000` violation.

### False positives

No clear false positive. What remains is all in `ambiguous`:

- `GEN-001`: no spec, 12 of 12 runs;
- `HDR-004`: billing B-3 put it in the violations table, the other runs left it as "Cannot be determined";
- `URL-003` for `/me`: 5 runs;
- audit on logout: 1 run.

Note: the last two items were moved into `ambiguous` after seeing the results ([Answer key changes](#answer-key-changes)).

### Conclusions

1. **These two samples are too easy to measure misses.** Both set-ups reached 100% in every run, so how much an AI misses on harder violations is still unknown. There were no stable or random misses to analyse.
2. **A and B have the same coverage.** A found more violations outside the key on billing (6.0 against 3.7), most clearly U05 (3/3 against 0/3) and U07 (2/3 against 0/3). That is 3 runs each on one sample: a weak signal, not enough to conclude.
3. **The real disagreement was in the documents.** `rules.md` URL-003 says `me` must be in `plural_allowlist`, while CI allowed it already. 5 of 12 runs reported it as a violation. The repo owner chose to make CI follow `rules.md`: the shared list `DEFAULT_PLURAL_ALLOWLIST` was dropped. Every name that does not end in "s" (`me`, `settings`…) must now be declared in the project's config.

### Limits of this measurement

- The same model family wrote the samples, planted the violations and graded them. Hand-planted violations tend to sit in one place and are easier to see than those a real AI makes.
- Each sample is about 1,000 lines and can be read in one pass. A larger service may give different results.
- This measured only **grading**, not whether **writing** an API (by an AI or a generator) follows the conventions, which is the main purpose in purpose.md.
- Findings that hit the key were not all read again line by line. Only the 8 cases matched through the endpoint were.
