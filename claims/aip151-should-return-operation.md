---
id: "aip151-should-return-operation"
title: "AIP-151 says API methods that might take a significant amount of time should return a goog"
object_type: "claim"
status: "active"
statement: "AIP-151 says API methods that might take a significant amount of time should return a google.longrunning.Operation instead of the final response message."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a5"]
evidence:
  - atom: "a5"
    run: "api-design-261130"
    source: "google-aip-dev-151"
    evidence_uri: "_evidence/api-design-261130/sources/aip-151.txt"
    quote: "Individual API methods that might take a significant amount of time to complete\nshould return a google.longrunning.Operation object instead of the\nultimate response message."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-151"
---

## Statement

AIP-151 says API methods that might take a significant amount of time should return a google.longrunning.Operation instead of the final response message.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
