---
id: "aip133-create-response-is-resource-v2"
title: "AIP-133 says the response message of a Create must be the resource itself; it should inclu"
object_type: "claim"
status: "active"
statement: "AIP-133 says the response message of a Create must be the resource itself; it should include the fully-populated resource, and must include any fields that were provided unless they are input only or a partial response is justified; when the Create is long-running, the response must be an Operation that resolves to the resource."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["d-01"]
evidence:
  - atom: "d-01"
    run: "api-design-261130"
    source: "google-aip-dev-133"
    evidence_uri: "_evidence/api-design-261130/sources/aip-133.txt"
    quote: "The response message must be the resource itself. There is no\nCreateBookResponse.\nThe response should include the fully-populated resource, and must\ninclude any fields that were provided unless they are input only (see\nAIP-203) or there is a reason to return a partial response (see\nAIP-157).\nIf the create RPC is long-running, the response\nmessage must be a google.longrunning.Operation which resolves to the\nresource itself."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-133"
---

## Statement

AIP-133 says the response message of a Create must be the resource itself; it should include the fully-populated resource, and must include any fields that were provided unless they are input only or a partial response is justified; when the Create is long-running, the response must be an Operation that resolves to the resource.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
