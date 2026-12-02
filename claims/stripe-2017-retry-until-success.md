---
id: "stripe-2017-retry-until-success"
title: "Stripe's 2017 post says a client that sees any kind of error can retry, and can continue t"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post says a client that sees any kind of error can retry, and can continue to retry until it verifiably succeeds, relying on idempotent server endpoints."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["g2"]
evidence:
  - atom: "g2"
    run: "api-design-261130"
    source: "stripe-com-blog-idempotency"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    quote: "When a client sees any kind of error, it can ensure the convergence of its own state with the server’s by retrying, and can continue to retry until it verifiably succeeds."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-idempotency"
  - link_type: "contradicts"
    target_id: "http-no-retry-of-failed-retry"
resolution: "Not reconciled by either source. RFC 9110 states, with SHOULD NOT strength, that a client should not automatically retry a failed automatic retry; the 2017 Stripe post advises retrying until success against idempotent endpoints and does not address that sentence. The pack takes RFC 9110 as the default for HTTP clients and presents repeated automatic retry as Stripe's design advice, which departs from that default. Idempotency, backoff and jitter are not shown by these sources to remove it."
---

## Statement

Stripe's 2017 post says a client that sees any kind of error can retry, and can continue to retry until it verifiably succeeds, relying on idempotent server endpoints.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
