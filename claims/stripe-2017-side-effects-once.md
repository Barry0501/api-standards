---
id: "stripe-2017-side-effects-once"
title: "Stripe's 2017 post describes idempotent endpoints as callable any number of times while gu"
object_type: "claim"
status: "deprecated"
statement: "Stripe's 2017 post describes idempotent endpoints as callable any number of times while guaranteeing that side effects only occur once, wording that differs from RFC 9110, which allows other non-idempotent side effects per request."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["f3"]
evidence:
  - atom: "f3"
    run: "api-design-261130"
    source: "stripe-com-blog-idempotency"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    quote: "The easiest way to address inconsistencies in distributed state caused by failures is to implement server endpoints so that they’re idempotent, which means that they can be called any number of times while guaranteeing that side effects only occur once."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-idempotency"
  - link_type: "contradicts"
    target_id: "http-idempotent-methods"
resolution: "A difference in wording, and both stand in their own scope. For HTTP method semantics RFC 9110 governs: idempotency concerns the intended effect of the request, and incidental side effects such as logging are allowed. The pack reads the 2017 Stripe sentence as an informal description of not repeating the requested effect, such as a second charge; that reading is the pack's inference."
superseded_by: "stripe-2017-idempotent-effects-once"
---

## Statement

Stripe's 2017 post describes idempotent endpoints as callable any number of times while guaranteeing that side effects only occur once, wording that differs from RFC 9110, which allows other non-idempotent side effects per request.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
