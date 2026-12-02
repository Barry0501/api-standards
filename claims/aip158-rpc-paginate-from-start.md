---
id: "aip158-rpc-paginate-from-start"
title: "AIP-158 requires RPCs returning collections to paginate from the outset, because adding pa"
object_type: "claim"
status: "active"
statement: "AIP-158 requires RPCs returning collections to paginate from the outset, because adding pagination to an existing method is backwards-incompatible."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a8"]
evidence:
  - atom: "a8"
    run: "api-design-261130"
    source: "google-aip-dev-158"
    evidence_uri: "_evidence/api-design-261130/sources/aip-158.txt"
    quote: "RPCs returning collections of data must provide pagination at the outset,\nas it is a backwards-incompatible change to add\npagination to an existing method."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-158"
---

## Statement

AIP-158 requires RPCs returning collections to paginate from the outset, because adding pagination to an existing method is backwards-incompatible.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
