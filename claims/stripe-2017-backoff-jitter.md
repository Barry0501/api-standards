---
id: "stripe-2017-backoff-jitter"
title: "Stripe's 2017 post says clients that fail close together can hammer a troubled server with"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post says clients that fail close together can hammer a troubled server with aligned retries even with backoff, and that random jitter on wait times spreads them out."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a31"]
evidence:
  - atom: "a31"
    run: "api-design-261130"
    source: "stripe-com-blog-idempotency"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    quote: "If a problem with a server causes a large number of clients to fail at close to the same time, then even with back off, their retry schedules could be aligned closely enough that the retries will hammer the troubled server. This is known as the thundering herd problem.\nWe can address thundering herd by adding some amount of random “jitter” to each client’s wait time. This will space out requests across all clients, and give the server some breathing room to recover."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-idempotency"
---

## Statement

Stripe's 2017 post says clients that fail close together can hammer a troubled server with aligned retries even with backoff, and that random jitter on wait times spreads them out.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
