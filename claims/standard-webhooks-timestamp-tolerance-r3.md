---
id: "standard-webhooks-timestamp-tolerance-r3"
title: "Standard Webhooks says to check that webhook-timestamp is within an allowed tolerance to p"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks says to check that webhook-timestamp is within an allowed tolerance to prevent replay attacks, and to use webhook-id as an idempotency key to prevent accidentally processing a webhook more than once, giving storage of IDs for 5 minutes as an example. Separately, it recommends that producers retry delivery over a schedule spanning multiple days."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q7", "q7b"]
evidence:
  - atom: "q7"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "Make sure to verify the `webhook-timestamp` header has a timestamp that is within some allowable tolerance of the current timestamp to prevent replay attacks.\n- Use the `webhook-id` header as an idempotency key to prevent accidentally processing the same webhook more than once (e.g. save the IDs in redis for 5 minutes)."
  - atom: "q7b"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "It's recommended to retry delivery following a retry schedule spanning multiple days, with an exponential backoff."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-timestamp-tolerance-v4"
---

## Statement

Standard Webhooks says to check that webhook-timestamp is within an allowed tolerance to prevent replay attacks, and to use webhook-id as an idempotency key to prevent accidentally processing a webhook more than once, giving storage of IDs for 5 minutes as an example. Separately, it recommends that producers retry delivery over a schedule spanning multiple days.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
