---
id: "stripe-2017-keyed-retry-replay"
title: "Stripe's 2017 post describes that, with idempotency keys, a client retries with the same I"
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post describes that, with idempotency keys, a client retries with the same ID; if the operation had succeeded but the response was lost, the server replies with the cached result."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a33"]
evidence:
  - atom: "a33"
    run: "api-design-261130"
    source: "stripe-com-blog-idempotency"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    quote: "This is where idempotency keys come into play. When performing a request, a client generates a unique ID to identify just that operation and sends it up to the server along with the normal payload. The server receives the ID and correlates it with the state of the request on its end. If the client notices a failure, it retries the request with the same ID, and from there it’s up to the server to figure out what to do with it.\nIf we consider our sample network failure cases from above:\nOn retrying a connection failure, on the second request the server will see the ID for the first time, and process it normally.\nOn a failure midway through an operation, the server picks up the work and carries it through. The exact behavior is heavily dependent on implementation, but if the previous operation was successfully rolled back by way of an ACID database, it’ll be safe to retry it wholesale. Otherwise, state is recovered and the call is continued.\nOn a response failure (i.e. the operation executed successfully, but the client couldn’t get the result), the server simply replies with a cached result of the successful operation."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-idempotency"
---

## Statement

Stripe's 2017 post describes that, with idempotency keys, a client retries with the same ID; if the operation had succeeded but the response was lost, the server replies with the cached result.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
