---
id: "standard-webhooks-timestamp-tolerance-v4"
title: "Standard Webhooks says to check that webhook-timestamp is within an allowed tolerance of t"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says to check that webhook-timestamp is within an allowed tolerance of the current time to prevent replay attacks, and to use webhook-id as an idempotency key to prevent accidentally processing the same webhook more than once, giving saving the IDs for 5 minutes only as an example (e.g.). It also says the ID stays the same however many times a failed webhook is retried."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["b4-08", "r2-82"]
evidence:
  - atom: "b4-08"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Make sure to verify the `webhook-timestamp` header has a timestamp that is within some allowable tolerance of the current timestamp to prevent replay attacks.\n- Use the `webhook-id` header as an idempotency key to prevent accidentally processing the same webhook more than once (e.g. save the IDs in redis for 5 minutes)."
  - atom: "r2-82"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "The unique identifier is a unique identifier associated with a specific event triggered, and it remains the same no matter how many times a webhook that has failed is retried."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says to check that webhook-timestamp is within an allowed tolerance of the current time to prevent replay attacks, and to use webhook-id as an idempotency key to prevent accidentally processing the same webhook more than once, giving saving the IDs for 5 minutes only as an example (e.g.). It also says the ID stays the same however many times a failed webhook is retried.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
