---
id: "aip133-create-fully-populated"
title: "AIP-133 says the Create response should include the fully populated resource, and must inc"
object_type: "claim"
status: "deprecated"
statement: "AIP-133 says the Create response should include the fully populated resource, and must include provided fields unless they are input only or there is a reason to return a partial response."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-13"]
evidence:
  - atom: "r2-13"
    run: "api-design-261130"
    source: "google-aip-dev-133"
    evidence_uri: "_evidence/api-design-261130/sources/aip-133.txt"
    quote: "The response should include the fully-populated resource, and must\ninclude any fields that were provided unless they are input only (see\nAIP-203) or there is a reason to return a partial response (see\nAIP-157)."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-133"
superseded_by: "aip133-create-response-is-resource"
---

## Statement

AIP-133 says the Create response should include the fully populated resource, and must include provided fields unless they are input only or there is a reason to return a partial response.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
