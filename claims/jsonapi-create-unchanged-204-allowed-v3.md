---
id: "jsonapi-create-unchanged-204-allowed-v3"
title: "JSON:API says that if a resource was created successfully and the server does not change i"
object_type: "claim"
status: "active"
statement: "JSON:API says that if a resource was created successfully and the server does not change it in any way (for example, by assigning an id or createdAt attribute), it MAY return 201 Created with a document that contains no primary data (other top-level members such as meta could be included), and MUST return either 201 Created with a response document as described there or 204 No Content with no response document; only servers that accept client-generated IDs can avoid assigning an id."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-30"]
evidence:
  - atom: "g-30"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "A server MAY return a 201 Created response with a document that contains\nno primary data if the requested resource has been created successfully and the\nserver does not change the resource in any way (for example, by assigning an\nid or createdAt attribute). Other top-level members, such as meta, could\nbe included in the response document."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

JSON:API says that if a resource was created successfully and the server does not change it in any way (for example, by assigning an id or createdAt attribute), it MAY return 201 Created with a document that contains no primary data (other top-level members such as meta could be included), and MUST return either 201 Created with a response document as described there or 204 No Content with no response document; only servers that accept client-generated IDs can avoid assigning an id.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
