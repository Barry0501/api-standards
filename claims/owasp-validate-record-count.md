---
id: "owasp-validate-record-count"
title: "OWASP API4:2023 advises server-side validation of query string and request body parameters"
object_type: "claim"
status: "active"
statement: "OWASP API4:2023 advises server-side validation of query string and request body parameters, especially the one controlling how many records a response returns."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a16"]
evidence:
  - atom: "a16"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa4-unrestricted"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api4-resources.txt"
    quote: "Add proper server-side validation for query string and request body\nparameters, specifically the one that controls the number of records to be\nreturned in the response."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa4-unrestricted"
---

## Statement

OWASP API4:2023 advises server-side validation of query string and request body parameters, especially the one controlling how many records a response returns.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
