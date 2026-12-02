---
id: "aip133-create-returns-resource"
title: "AIP-133 requires a standard Create RPC's response message to be the resource itself, with "
object_type: "claim"
status: "deprecated"
statement: "AIP-133 requires a standard Create RPC's response message to be the resource itself, with no separate response wrapper."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-12"]
evidence:
  - atom: "r2-12"
    run: "api-design-261130"
    source: "google-aip-dev-133"
    evidence_uri: "_evidence/api-design-261130/sources/aip-133.txt"
    quote: "The response message must be the resource itself. There is no\nCreateBookResponse."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-133"
superseded_by: "aip133-create-response-is-resource"
---

## Statement

AIP-133 requires a standard Create RPC's response message to be the resource itself, with no separate response wrapper.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
