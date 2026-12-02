---
id: "aip135-delete-response-v2"
title: "AIP-135 says a Delete RPC's response message should be google.protobuf.Empty, or the resou"
object_type: "claim"
status: "active"
statement: "AIP-135 says a Delete RPC's response message should be google.protobuf.Empty, or the resource itself if it is soft deleted; if the Delete is long-running, the response must be a google.longrunning.Operation that resolves to the correct response."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["d-02"]
evidence:
  - atom: "d-02"
    run: "api-design-261130"
    source: "google-aip-dev-135"
    evidence_uri: "_evidence/api-design-261130/sources/aip-135.txt"
    quote: "The response message should be google.protobuf.Empty.\nIf the resource is soft deleted, the response message\nshould be the resource itself.\nIf the delete RPC is long-running, the response\nmessage must be a google.longrunning.Operation which resolves to the\ncorrect response."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-135"
---

## Statement

AIP-135 says a Delete RPC's response message should be google.protobuf.Empty, or the resource itself if it is soft deleted; if the Delete is long-running, the response must be a google.longrunning.Operation that resolves to the correct response.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
