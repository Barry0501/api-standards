---
id: "aip158-opaque-page-tokens"
title: "AIP-158 page tokens must be opaque URL-safe strings that users cannot parse."
object_type: "claim"
status: "active"
statement: "AIP-158 page tokens must be opaque URL-safe strings that users cannot parse."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a7"]
evidence:
  - atom: "a7"
    run: "api-design-261130"
    source: "google-aip-dev-158"
    evidence_uri: "_evidence/api-design-261130/sources/aip-158.txt"
    quote: "Page tokens provided by APIs must be opaque (but URL-safe) strings, and\nmust not be user-parseable."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-158"
---

## Statement

AIP-158 page tokens must be opaque URL-safe strings that users cannot parse.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
