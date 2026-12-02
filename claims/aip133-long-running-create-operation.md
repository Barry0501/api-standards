---
id: "aip133-long-running-create-operation"
title: "AIP-133 requires a long-running Create RPC to return a google.longrunning.Operation that r"
object_type: "claim"
status: "active"
statement: "AIP-133 requires a long-running Create RPC to return a google.longrunning.Operation that resolves to the resource."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-43"]
evidence:
  - atom: "r2-43"
    run: "api-design-261130"
    source: "google-aip-dev-133"
    evidence_uri: "_evidence/api-design-261130/sources/aip-133.txt"
    quote: "If the create RPC is long-running, the response\nmessage must be a google.longrunning.Operation which resolves to the\nresource itself."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-133"
---

## Statement

AIP-133 requires a long-running Create RPC to return a google.longrunning.Operation that resolves to the resource.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
