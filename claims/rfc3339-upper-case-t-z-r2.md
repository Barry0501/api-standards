---
id: "rfc3339-upper-case-t-z-r2"
title: "In RFC 3339 date-time syntax, T and Z may also be lower case; specifications used where ca"
object_type: "claim"
status: "active"
statement: "In RFC 3339 date-time syntax, T and Z may also be lower case; specifications used where case matters MAY require upper case, and applications that generate the format SHOULD use upper case letters."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p2", "b3-p2"]
evidence:
  - atom: "p2"
    run: "api-gaps-261201b"
    source: "www-rfc-editor-org-rfc-rfc3339-txt"
    evidence_uri: "_evidence/api-gaps-261201b/sources/rfc3339.txt"
    quote: "NOTE: Per [ABNF] and ISO8601, the \"T\" and \"Z\" characters in this\nsyntax may alternatively be lower case \"t\" or \"z\" respectively.\nThis date/time format may be used in some environments or contexts\nthat distinguish between the upper- and lower-case letters 'A'-'Z'\nand 'a'-'z' (e.g. XML). Specifications that use this format in\nsuch environments MAY further limit the date/time syntax so that\nthe letters 'T' and 'Z' used in the date/time syntax must always\nbe upper case. Applications that generate this format SHOULD use\nupper case letters."
  - atom: "b3-p2"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc3339-txt"
    evidence_uri: "_evidence/api-design-261130/sources/rfc3339.txt"
    quote: "NOTE: Per [ABNF] and ISO8601, the \"T\" and \"Z\" characters in this\nsyntax may alternatively be lower case \"t\" or \"z\" respectively.\nThis date/time format may be used in some environments or contexts\nthat distinguish between the upper- and lower-case letters 'A'-'Z'\nand 'a'-'z' (e.g. XML). Specifications that use this format in\nsuch environments MAY further limit the date/time syntax so that\nthe letters 'T' and 'Z' used in the date/time syntax must always\nbe upper case. Applications that generate this format SHOULD use\nupper case letters."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc3339-txt"
---

## Statement

In RFC 3339 date-time syntax, T and Z may also be lower case; specifications used where case matters MAY require upper case, and applications that generate the format SHOULD use upper case letters.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
