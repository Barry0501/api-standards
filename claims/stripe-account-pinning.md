---
id: "stripe-account-pinning"
title: "Stripe's 2017 post says an account is pinned to the newest version available on its first "
object_type: "claim"
status: "active"
statement: "Stripe's 2017 post says an account is pinned to the newest version available on its first API request, and later calls use that version by default; individual requests can override it with the Stripe-Version header."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a38"]
evidence:
  - atom: "a38"
    run: "api-design-261130"
    source: "stripe-com-blog-api-versioning"
    evidence_uri: "_evidence/api-design-261130/sources/stripe-versioning.txt"
    quote: "The first time a user makes an API request, their account is automatically pinned to the most recent version available, and from then on, every API call they make is assigned that version implicitly. This approach guarantees that users don’t accidentally receive a breaking change and makes initial integration less painful by reducing the amount of necessary configuration. Users can override the version of any single request by manually setting the Stripe-Version header, or upgrade their account’s pinned version from Stripe’s dashboard."
link_types:
  - link_type: "supported-by"
    target_id: "stripe-com-blog-api-versioning"
---

## Statement

Stripe's 2017 post says an account is pinned to the newest version available on its first API request, and later calls use that version by default; individual requests can override it with the Stripe-Version header.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
