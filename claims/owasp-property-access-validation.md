---
id: "owasp-property-access-validation"
title: "OWASP API3:2023 says that when a user may access an object, it is important to validate th"
object_type: "claim"
status: "active"
statement: "OWASP API3:2023 says that when a user may access an object, it is important to validate that the user also has access to the specific properties they are trying to access."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a15"]
evidence:
  - atom: "a15"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa3-broken-object"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api3-property.txt"
    quote: "When allowing a user to access an object using an API endpoint, it is important\nto validate that the user has access to the specific object properties they are\ntrying to access."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa3-broken-object"
---

## Statement

OWASP API3:2023 says that when a user may access an object, it is important to validate that the user also has access to the specific properties they are trying to access.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
