---
id: "jsonapi-create-201-primary-data"
title: "In JSON:API, when a resource is created and the server changes it in any way, such as by a"
object_type: "claim"
status: "active"
statement: "In JSON:API, when a resource is created and the server changes it in any way, such as by assigning an id, the server MUST return 201 with a document containing the resource as primary data."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-17"]
evidence:
  - atom: "r2-17"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "If the requested resource has been created successfully and the server changes\nthe resource in any way (for example, by assigning an id), the server MUST\nreturn a 201 Created response and a document that contains the resource as\nprimary data."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

In JSON:API, when a resource is created and the server changes it in any way, such as by assigning an id, the server MUST return 201 with a document containing the resource as primary data.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
