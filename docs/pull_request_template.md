## Description of changes

<!-- What changed and why. Link the ticket if there is one. -->

## API conventions checklist (confirmed by reviewer)

Covers only the points CI cannot check automatically. Each code links to its full rule, reason and examples
in `docs/rules.md` of the api-standards repo, at the version your CI uses. Mark "not applicable" if the PR does not touch them.

### Independent review
- [ ] The three-step review (`/api-standards:review`) ran on this change, by an agent or person who did not write the code; its verdict (`PASS`, `FAIL` or `UNCLEAR`) and every cell it could not determine are pasted below
- [ ] If the service has its own rules (`project_rules` in the api-standards config), the review graded them too, and nothing in `project_rules.dir` (rule text, registry, Spectral ruleset, samples, check scripts) was changed to make this PR pass

### Group 1 — do not approve if any item fails
- [ ] [URL-003](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#url-003): new resources are plural nouns (Spectral only checks that the segment ends in "s")
- [ ] [MTH-002](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#mth-002): GET endpoints do not modify data
- [ ] [STS-002](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#sts-002): status codes are used with the correct meaning (400/422, 409/412, 403/404)
- [ ] [ERR-004](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#err-004): error messages do not expose technical details
- [ ] [RES-007](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#res-007): no code reads a request body without the size limit, on routes without a session too (CI probes only operations with a JSON body)
- [ ] [ERR-006](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#err-006): every 422 lists one `details` entry per invalid field, not only the first (CI checks only the 422s its probes reach)
- [ ] [HDR-003](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#hdr-003): the session cookie has `HttpOnly; Secure; SameSite=Lax; Path=/` and no `Domain`; logout invalidates it; writes reject a missing or foreign `Origin` (only a request with a bearer token and no cookie is exempt); a request with both credentials gets `400`; a bearer token expires, can be revoked, and no browser client holds one; a refresh token works once
- [ ] [REL-002](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#rel-002): new write operations are audited
- [ ] [tenant_id](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#no-code) comes only from the authenticated session; new queries are filtered by it
- [ ] The [acting user](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#no-code) comes only from the authenticated session, never from a user ID in the path, query or body
- [ ] [Permissions](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#no-code) are checked per object; new business permissions have tests
- [ ] Prices and totals are calculated by the server ([DAT-005](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#dat-005)); the formulas have unit tests
- [ ] [Sensitive data](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#no-code) is neither returned nor logged

### Group 2 — checked only by review; a violation needs an approved waiver
- [ ] [GEN-003](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#gen-003): responses go through a DTO, never a database entity
- [ ] [REL-001](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#rel-001): multi-step writes run in a single transaction, with no external calls mid-transaction
- [ ] [REL-007](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#rel-007): every new outbound call (HTTP, database, cache, queue) has an explicit timeout; a failing dependency returns `503`
- [ ] [MTH-004](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#mth-004): partial updates use PATCH; fields not sent stay unchanged, `null` clears a field
- [ ] [REL-003](https://github.com/my-org/api-standards/blob/v1.0.0/docs/rules.md#rel-003): DELETE is a soft delete (`deleted_at`); any hard delete has a stated reason and is audited

### Group 2 waivers
- [ ] Every remaining Group 2 warning or review finding has a waiver in the waiver book (`paths.waivers`, `api-standards/waivers.yaml`) (rule code, target, reason, compensating control, at most 14 days)
- [ ] A backend lead has approved those waivers
