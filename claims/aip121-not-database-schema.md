---
id: "aip121-not-database-schema"
title: "AIP-121 calls an API identical to the underlying database schema an anti-pattern because i"
object_type: "claim"
status: "active"
statement: "AIP-121 calls an API identical to the underlying database schema an anti-pattern because it tightly couples the surface to the underlying system."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a2"]
evidence:
  - atom: "a2"
    run: "api-design-261130"
    source: "google-aip-dev-121"
    evidence_uri: "_evidence/api-design-261130/sources/aip-121.txt"
    quote: "In fact, having an API that is identical to the underlying\ndatabase schema is actually an anti-pattern, as it tightly couples the surface\nto the underlying system."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-121"
---

## Statement

AIP-121 calls an API identical to the underlying database schema an anti-pattern because it tightly couples the surface to the underlying system.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
