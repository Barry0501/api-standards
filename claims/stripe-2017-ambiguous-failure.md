---
id: "stripe-2017-ambiguous-failure"
title: "Stripe's 2017 post says that after many kinds of failure the client cannot tell whether th"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post says that after many kinds of failure the client cannot tell whether the operation succeeded, so it does not know whether a retry is safe."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a30"]
evidence:
  - atom: "a30"
    run: "api-design-261130"
    source: "stripe-com-blog-idempotency"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    quote: "In many others though, the success of the operation is ambiguous from the perspective of the client, and it doesn’t know whether retrying the operation is safe."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-idempotency"
---

## Statement

Stripe's 2017 post says that after many kinds of failure the client cannot tell whether the operation succeeded, so it does not know whether a retry is safe.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
