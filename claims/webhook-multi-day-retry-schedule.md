---
id: "webhook-multi-day-retry-schedule"
title: "Standard Webhooks recommends retrying delivery on a schedule spanning multiple days with e"
object_type: "claim"
status: "active"
statement: "Standard Webhooks recommends retrying delivery on a schedule spanning multiple days with exponential backoff, plus some random jitter."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["f-03"]
evidence:
  - atom: "f-03"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "It's recommended to retry delivery following a retry schedule spanning multiple days, with an exponential backoff. It's recommended to also add some level of random jitter to retries"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks recommends retrying delivery on a schedule spanning multiple days with exponential backoff, plus some random jitter.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
