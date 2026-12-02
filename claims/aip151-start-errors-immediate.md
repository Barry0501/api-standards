---
id: "aip151-start-errors-immediate"
title: "AIP-151 requires errors that prevent a long-running operation from starting to be returned"
object_type: "claim"
status: "active"
statement: "AIP-151 requires errors that prevent a long-running operation from starting to be returned as an ordinary error response."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-47"]
evidence:
  - atom: "r2-47"
    run: "api-design-261130"
    source: "google-aip-dev-151"
    evidence_uri: "_evidence/api-design-261130/sources/aip-151.txt"
    quote: "Errors that prevent a long-running operation from starting must return an\nerror response (AIP-193), similar to any other method."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-151"
---

## Statement

AIP-151 requires errors that prevent a long-running operation from starting to be returned as an ordinary error response.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
