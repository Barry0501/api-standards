---
id: "aip135-delete-returns-empty"
title: "AIP-135 says a Delete RPC should return an empty message, or the resource itself when the "
object_type: "claim"
status: "deprecated"
statement: "AIP-135 says a Delete RPC should return an empty message, or the resource itself when the resource is soft deleted."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-35"]
evidence:
  - atom: "r2-35"
    run: "api-design-261130"
    source: "google-aip-dev-135"
    evidence_uri: "_evidence/api-design-261130/sources/aip-135.txt"
    quote: "The response message should be google.protobuf.Empty.\nIf the resource is soft deleted, the response message\nshould be the resource itself."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-135"
superseded_by: "aip135-delete-response-v2"
---

## Statement

AIP-135 says a Delete RPC should return an empty message, or the resource itself when the resource is soft deleted.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
