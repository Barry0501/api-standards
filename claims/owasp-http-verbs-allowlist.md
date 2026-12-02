---
id: "owasp-http-verbs-allowlist"
title: "API8:2023 advises stating which HTTP verbs each API accepts and disabling all others."
object_type: "claim"
status: "active"
statement: "API8:2023 advises stating which HTTP verbs each API accepts and disabling all others."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a20"]
evidence:
  - atom: "a20"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa8-security"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api8-misconfig.txt"
    quote: "Be specific about which HTTP verbs each API can be accessed by: all other\nHTTP verbs should be disabled (e.g. HEAD)."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa8-security"
---

## Statement

API8:2023 advises stating which HTTP verbs each API accepts and disabling all others.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
