---
id: "rfc9110-put-validator-only-untransformed"
title: "RFC 9110 forbids a validator such as ETag in a successful PUT response unless the request'"
object_type: "claim"
status: "active"
statement: "RFC 9110 forbids a validator such as ETag in a successful PUT response unless the request's representation data was saved without transformation (and the validator reflects the new representation)."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-06"]
evidence:
  - atom: "r2-06"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "An origin server MUST NOT send a validator field\n(Section 8.8), such as an ETag or\nLast-Modified field, in a successful response to PUT unless\nthe request's representation data was saved without any transformation\napplied to the content (i.e., the resource's new representation data is\nidentical to the content received in the PUT request) and the\nvalidator field value reflects the new representation."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 forbids a validator such as ETag in a successful PUT response unless the request's representation data was saved without transformation (and the validator reflects the new representation).

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
