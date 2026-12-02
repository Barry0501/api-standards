---
id: "jsonapi-create-unchanged-204-allowed-v2"
title: "JSON:API says that if the resource was created successfully and the server does not change"
object_type: "claim"
status: "deprecated"
statement: "JSON:API says that if the resource was created successfully and the server does not change it in any way (for example by assigning an id or createdAt attribute), the server MUST return either 201 Created with a response document or 204 No Content with no response document."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-21", "g-22"]
evidence:
  - atom: "g-21"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "If the requested resource has been created successfully and the server does not\nchange the resource in any way (for example, by assigning an id or createdAt\nattribute), the server MUST return either a 201 Created status code and\nresponse document (as described above) or a 204 No Content status code with no\nresponse document."
  - atom: "g-22"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "Note: Only servers that accept Client-Generated\nIDs can avoid assigning an id to a new resource."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
superseded_by: "jsonapi-create-unchanged-204-allowed-v3"
---

## Statement

JSON:API says that if the resource was created successfully and the server does not change it in any way (for example by assigning an id or createdAt attribute), the server MUST return either 201 Created with a response document or 204 No Content with no response document.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
