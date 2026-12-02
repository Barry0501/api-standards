---
id: "stripe-2017-idempotency-keys"
title: "Stripe's 2017 post describes idempotency keys: the client generates a unique ID for one op"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post describes idempotency keys: the client generates a unique ID for one operation and retries with the same ID, and the server decides how to handle it from the state it correlates with that ID."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a32"]
evidence:
  - atom: "a32"
    run: "api-design-261130"
    source: "stripe-com-blog-idempotency"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    quote: "This is where idempotency keys come into play. When performing a request, a client generates a unique ID to identify just that operation and sends it up to the server along with the normal payload. The server receives the ID and correlates it with the state of the request on its end. If the client notices a failure, it retries the request with the same ID, and from there it’s up to the server to figure out what to do with it."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-idempotency"
---

## Statement

Stripe's 2017 post describes idempotency keys: the client generates a unique ID for one operation and retries with the same ID, and the server decides how to handle it from the state it correlates with that ID.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
