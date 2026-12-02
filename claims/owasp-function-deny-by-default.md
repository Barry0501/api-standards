---
id: "owasp-function-deny-by-default"
title: "API5:2023 advises that authorization enforcement deny all access by default and require ex"
object_type: "claim"
status: "active"
statement: "API5:2023 advises that authorization enforcement deny all access by default and require explicit role grants for every function."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a17"]
evidence:
  - atom: "a17"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa5-broken-function"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api5-bfla.txt"
    quote: "The enforcement mechanism(s) should deny all access by default, requiring\nexplicit grants to specific roles for access to every function."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa5-broken-function"
---

## Statement

API5:2023 advises that authorization enforcement deny all access by default and require explicit role grants for every function.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
