---
id: "aip151-standard-methods-may-return-operation"
title: "AIP-151 allows Create, Update and Delete to return an Operation, whose declared response t"
object_type: "claim"
status: "active"
statement: "AIP-151 allows Create, Update and Delete to return an Operation, whose declared response type must be the one expected for that standard method."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-46"]
evidence:
  - atom: "r2-46"
    run: "api-design-261130"
    source: "google-aip-dev-151"
    evidence_uri: "_evidence/api-design-261130/sources/aip-151.txt"
    quote: "APIs may return an Operation from the Create,\nUpdate, or Delete standard methods if appropriate. In\nthis case, the response type in the operation_info annotation must be the\nstandard and expected response type for that standard method."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-151"
---

## Statement

AIP-151 allows Create, Update and Delete to return an Operation, whose declared response type must be the one expected for that standard method.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
