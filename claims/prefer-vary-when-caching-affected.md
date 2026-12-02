---
id: "prefer-vary-when-caching-affected"
title: "When a server supports a preference that might vary a cache's handling of a response, RFC "
object_type: "claim"
status: "active"
statement: "When a server supports a preference that might vary a cache's handling of a response, RFC 7240 requires a Vary header listing Prefer, whether or not the client used Prefer (Vary: * is the stated alternative)."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-25"]
evidence:
  - atom: "r2-25"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc7240-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    quote: "If a server supports the optional\napplication of a preference that might result in a variance to a\ncache's handling of a response entity, a Vary header field MUST be\nincluded in the response listing the Prefer header field regardless\nof whether the client actually used Prefer in the request.\nAlternatively, the server MAY include a Vary header with the special\nvalue \"*\" as defined by [RFC7231], Section 8.2.1."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc7240-html"
---

## Statement

When a server supports a preference that might vary a cache's handling of a response, RFC 7240 requires a Vary header listing Prefer, whether or not the client used Prefer (Vary: * is the stated alternative).

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
