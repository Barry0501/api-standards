---
id: "rfc9110-200-content-by-method"
title: "RFC 9110 summarises the content of a 200 response by method: for POST it is the status of,"
object_type: "claim"
status: "active"
statement: "RFC 9110 summarises the content of a 200 response by method: for POST it is the status of, or results obtained from, the action; for PUT and DELETE it is the status of the action."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-03"]
evidence:
  - atom: "r3-03"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "The content sent in a 200 response depends on the request\nmethod. For the methods defined by this specification, the intended meaning\nof the content can be summarized as:¶\nTable 6\nRequest Method\nResponse content is a representation of:\nGET\nthe target resource\nHEAD\nthe target resource, like GET, but without\ntransferring the representation data\nPOST\nthe status of, or results obtained from, the action\nPUT, DELETE\nthe status of the action"
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 summarises the content of a 200 response by method: for POST it is the status of, or results obtained from, the action; for PUT and DELETE it is the status of the action.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
