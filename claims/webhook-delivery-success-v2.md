---
id: "webhook-delivery-success-v2"
title: "Standard Webhooks counts a delivery as successful if it was answered with a 2xx status cod"
object_type: "claim"
status: "active"
statement: "Standard Webhooks counts a delivery as successful if it was answered with a 2xx status code and as a failure in any other scenario, and its suggested status code handling treats 3xx as failure, recommending that the webhook URL be updated rather than redirects followed."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-13"]
evidence:
  - atom: "g-13"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "A webhook delivery is considered successful if it was responded to with a `2xx` status code (status codes 200-299), and it is considered a failure in any other scenario. Example failure scenarios include non-`2xx` response status codes (e.g: 404 and 500), request timeouts (see next section), connection resets, and more.\nIt's important to follow HTTP etiquette when sending webhooks, and respond to HTTP status codes appropriately. Here is the suggested status code handling:\n- `2xx`: Success.\n- `3xx`: Failure. Following redirects causes unnecessary load on both the sender and the receiver, it's therefore recommended to update the webhook URL instead."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks counts a delivery as successful if it was answered with a 2xx status code and as a failure in any other scenario, and its suggested status code handling treats 3xx as failure, recommending that the webhook URL be updated rather than redirects followed.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
