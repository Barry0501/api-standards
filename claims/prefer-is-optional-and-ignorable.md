---
id: "prefer-is-optional-and-ignorable"
title: "RFC 7240 requires a server that does not recognize or cannot comply with a preference to i"
object_type: "claim"
status: "active"
statement: "RFC 7240 requires a server that does not recognize or cannot comply with a preference to ignore it and continue processing without signaling an error."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-21"]
evidence:
  - atom: "r2-21"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc7240-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    quote: "A server that does not recognize or is unable to comply with\nparticular preference tokens in the Prefer header field of a request\nMUST ignore those tokens and continue processing instead of signaling\nan error."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc7240-html"
---

## Statement

RFC 7240 requires a server that does not recognize or cannot comply with a preference to ignore it and continue processing without signaling an error.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
