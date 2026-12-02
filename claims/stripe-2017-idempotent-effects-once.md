---
id: "stripe-2017-idempotent-effects-once"
title: "Stripe's 2017 post describes idempotent endpoints as callable any number of times while gu"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post describes idempotent endpoints as callable any number of times while guaranteeing that side effects only occur once."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["g3"]
evidence:
  - atom: "g3"
    run: "api-design-261130"
    source: "stripe-com-blog-idempotency"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    quote: "The easiest way to address inconsistencies in distributed state caused by failures is to implement server endpoints so that they’re idempotent, which means that they can be called any number of times while guaranteeing that side effects only occur once."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-idempotency"
  - link_type: "contradicts"
    target_id: "http-idempotency-requested-effect"
resolution: "A difference in wording, and both stand in their own scope. For HTTP method semantics RFC 9110 governs: idempotency concerns the requested effect, and a server may have other non-idempotent side effects per request. The pack reads the 2017 Stripe sentence as an informal description of not repeating the requested effect; that reading is the pack's inference."
---

## Statement

Stripe's 2017 post describes idempotent endpoints as callable any number of times while guaranteeing that side effects only occur once.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
