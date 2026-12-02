---
id: "aip135-long-running-delete"
title: "AIP-135 requires a long-running Delete RPC to return a google.longrunning.Operation that r"
object_type: "claim"
status: "active"
statement: "AIP-135 requires a long-running Delete RPC to return a google.longrunning.Operation that resolves to the correct response."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-45"]
evidence:
  - atom: "r2-45"
    run: "api-design-261130"
    source: "google-aip-dev-135"
    evidence_uri: "_evidence/api-design-261130/sources/aip-135.txt"
    quote: "If the delete RPC is long-running, the response\nmessage must be a google.longrunning.Operation which resolves to the\ncorrect response."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-135"
---

## Statement

AIP-135 requires a long-running Delete RPC to return a google.longrunning.Operation that resolves to the correct response.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
