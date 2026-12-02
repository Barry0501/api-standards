---
id: "aip151-execution-error-field"
title: "AIP-151 requires an operation that fails during execution to return an error response plac"
object_type: "claim"
status: "active"
statement: "AIP-151 requires an operation that fails during execution to return an error response placed in the Operation.error field."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a4"]
evidence:
  - atom: "a4"
    run: "api-design-261130"
    source: "google-aip-dev-151"
    evidence_uri: "_evidence/api-design-261130/sources/aip-151.txt"
    quote: "Operations that fail during their execution phase must return an\nerror response (AIP-193), placed in the Operation.error google.rpc.Status\nfield."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-151"
---

## Statement

AIP-151 requires an operation that fails during execution to return an error response placed in the Operation.error field.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
