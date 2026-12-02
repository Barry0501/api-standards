---
id: "rfc9110-put-existing-200-or-204"
title: "RFC 9110 requires 200 (OK) or 204 (No Content) when a PUT successfully modifies an existin"
object_type: "claim"
status: "active"
statement: "RFC 9110 requires 200 (OK) or 204 (No Content) when a PUT successfully modifies an existing representation of the target resource in accordance with the enclosed representation."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-02"]
evidence:
  - atom: "r3-02"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "If the\ntarget resource does have a current representation and that representation is\nsuccessfully modified in accordance with the state of the enclosed\nrepresentation, then the origin server MUST send either a\n200 (OK) or a 204 (No Content) response to\nindicate successful completion of the request."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 requires 200 (OK) or 204 (No Content) when a PUT successfully modifies an existing representation of the target resource in accordance with the enclosed representation.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
