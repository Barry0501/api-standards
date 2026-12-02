---
id: "rfc9110-put-create-201"
title: "RFC 9110 requires 201 (Created) when a PUT successfully creates a representation for a tar"
object_type: "claim"
status: "active"
statement: "RFC 9110 requires 201 (Created) when a PUT successfully creates a representation for a target resource that had none."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-04"]
evidence:
  - atom: "r2-04"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "If the target resource does not have a current representation and\nthe PUT successfully creates one, then the origin server MUST inform\nthe user agent by sending a 201 (Created) response."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 requires 201 (Created) when a PUT successfully creates a representation for a target resource that had none.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
