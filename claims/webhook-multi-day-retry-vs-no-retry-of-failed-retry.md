---
id: "webhook-multi-day-retry-vs-no-retry-of-failed-retry"
title: "Standard Webhooks recommends that producers retry delivery on a schedule spanning multiple"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks recommends that producers retry delivery on a schedule spanning multiple days with exponential backoff, which conflicts with RFC 9110's statement that a client SHOULD NOT automatically retry a failed automatic retry."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["b4-10"]
evidence:
  - atom: "b4-10"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "It's recommended to retry delivery following a retry schedule spanning multiple days, with an exponential backoff."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
  - link_type: "contradicts"
    target_id: "http-no-retry-of-failed-retry"
resolution: "Both stand; neither source reconciles them. RFC 9110 gives a SHOULD NOT about a client automatically retrying a failed automatic retry. Standard Webhooks recommends producers retry over several days. Its unchanged webhook-id can support consumer deduplication only while the consumer retains the ID; the spec gives five minutes as an example, not a guarantee of retention or atomic deduplication. The pack picks no winner; a webhook producer has to decide knowingly to depart from the RFC 9110 default."
superseded_by: "webhook-multi-day-retry-schedule"
---

## Statement

Standard Webhooks recommends that producers retry delivery on a schedule spanning multiple days with exponential backoff, which conflicts with RFC 9110's statement that a client SHOULD NOT automatically retry a failed automatic retry.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
