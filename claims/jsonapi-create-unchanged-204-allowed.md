---
id: "jsonapi-create-unchanged-204-allowed"
title: "JSON:API allows 204 with no document, as an alternative to 201 with a document, when a res"
object_type: "claim"
status: "deprecated"
statement: "JSON:API allows 204 with no document, as an alternative to 201 with a document, when a resource is created and the server does not change it in any way."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-18"]
evidence:
  - atom: "r2-18"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "If the requested resource has been created successfully and the server does not\nchange the resource in any way (for example, by assigning an id or createdAt\nattribute), the server MUST return either a 201 Created status code and\nresponse document (as described above) or a 204 No Content status code with no\nresponse document."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
superseded_by: "jsonapi-create-unchanged-204-allowed-v2"
---

## Statement

JSON:API allows 204 with no document, as an alternative to 201 with a document, when a resource is created and the server does not change it in any way.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
