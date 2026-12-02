---
id: "owasp-bola-object-checks"
title: "OWASP API1:2023 says every endpoint that takes an object ID and acts on the object should "
object_type: "claim"
status: "active"
statement: "OWASP API1:2023 says every endpoint that takes an object ID and acts on the object should check that the logged-in user may perform that action on that object."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a12"]
evidence:
  - atom: "a12"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa1-broken-object"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api1-bola.txt"
    quote: "Every API endpoint that receives an ID of an object, and performs any action\non the object, should implement object-level authorization checks. The checks\nshould validate that the logged-in user has permissions to perform the\nrequested action on the requested object."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa1-broken-object"
---

## Statement

OWASP API1:2023 says every endpoint that takes an object ID and acts on the object should check that the logged-in user may perform that action on that object.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
