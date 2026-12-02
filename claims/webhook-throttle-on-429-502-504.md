---
id: "webhook-throttle-on-429-502-504"
title: "Standard Webhooks recommends throttling further requests after 429, 502 or 504 responses."
object_type: "claim"
status: "active"
statement: "Standard Webhooks recommends throttling further requests after 429, 502 or 504 responses."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-89"]
evidence:
  - atom: "r2-89"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "`429 Too Many Requests`: This indicates a rate-limit has been met, and it's recommended to throttle additional requests.\n- `502 Bad Gateway` and `504 Gateway Timeout`: Both errors usually indicate that the server is under load, and it's recommended to throttle the requests."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks recommends throttling further requests after 429, 502 or 504 responses.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
