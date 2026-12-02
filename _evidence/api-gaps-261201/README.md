# Run api-gaps-261201 (candidate evidence)

20 claims in `evidence.jsonl`, 16 captures in `captures.jsonl` (raw and derived text).
A script confirmed each quote is in its capture, ignoring whitespace. That does not show that a
statement follows from its quote. No independent review.

All 20 are promoted into `claims/` with the pack tool's `promote-claim` (batch: `promote.jsonl`).
`evidence.jsonl` was written by `run record`; `evidence.draft.jsonl` is the earlier hand-written
ledger. No document cites the new claims yet. `review.json` of run api-design-261130 does not
cover them.

## Check of the proposed statements
| Statement given | Result | Claims |
|---|---|---|
| RFC 3339 for time format | Supported, with an update: RFC 9557 changes what `Z` means | n1-n4, n10 |
| Money as integer minor units plus ISO 4217, per AIP-143 | AIP-143 supports ISO 4217 only. It points to google.type.Money (units + nanos). Zalando uses a decimal amount. No frozen source here supports integer minor units | n5-n9 |
| Trace Context defines `traceparent` for tracing across services | Supported | n11-n13 |
| Standard Webhooks for webhooks | The spec covers it | n14-n17 |
| Plus the event part of Zalando for webhooks | Zalando's event rules are about publish-subscribe events; its one use of "webhook" is about OpenAPI document parts | n18 |
| oasdiff for breaking-change checks | Supported by the project's own docs; it judges the declared contract. Not run here | n19-n20 |

Opinions in the given text (order of work, "only if the backend sends events") are not claims.

## Not checked
- Errata of RFC 3339 and RFC 9557. ISO 4217 and ISO 8601 themselves were not fetched.
- Whether a newer Trace Context level exists. The page matches the 2026-11-30 capture byte for byte.
- Standard Webhooks extension documents. oasdiff's list of checks.
- GitHub files are pinned to a commit. AIP-143, Zalando, W3C and the websites are not versioned
  here; only the captured bytes and hash fix them.
