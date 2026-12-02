---
id: "rfc9110-delete-success-statuses"
title: "For a successfully applied DELETE, RFC 9110 says the origin server SHOULD send 202 if the "
object_type: "claim"
status: "active"
statement: "For a successfully applied DELETE, RFC 9110 says the origin server SHOULD send 202 if the action will likely succeed but is not yet enacted, 204 if it is enacted with no further information to supply, or 200 if it is enacted and the response includes a representation describing the status."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-32"]
evidence:
  - atom: "r2-32"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "If a DELETE method is successfully applied, the origin server SHOULD send¶\na 202 (Accepted) status code if the action will likely succeed but\nhas not yet been enacted,¶\na 204 (No Content) status code if the action has been\nenacted and no further information is to be supplied, or¶\na 200 (OK) status code if the action has been enacted and\nthe response message includes a representation describing the status."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

For a successfully applied DELETE, RFC 9110 says the origin server SHOULD send 202 if the action will likely succeed but is not yet enacted, 204 if it is enacted with no further information to supply, or 200 if it is enacted and the response includes a representation describing the status.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
