---
id: "prefer-return-representation-content-location"
title: "RFC 7240 says that the representation returned for return=representation might not be of t"
object_type: "claim"
status: "active"
statement: "RFC 7240 says that the representation returned for return=representation might not be of the effective request URI when the request affects another resource, and that Content-Location can identify its URI."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-71"]
evidence:
  - atom: "r2-71"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc7240-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    quote: "When honoring the \"return=representation\" preference, the returned\nrepresentation might not be a representation of the effective request\nURI when the request is affecting another resource. In such cases,\nthe Content-Location header can be used to identify the URI of the\nreturned representation."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc7240-html"
---

## Statement

RFC 7240 says that the representation returned for return=representation might not be of the effective request URI when the request affects another resource, and that Content-Location can identify its URI.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
