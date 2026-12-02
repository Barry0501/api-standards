---
id: "owasp-sensitive-business-flows"
title: "API6:2023: an endpoint is vulnerable if it exposes a sensitive business flow without appro"
object_type: "claim"
status: "deprecated"
statement: "API6:2023: an endpoint is vulnerable if it exposes a sensitive business flow without appropriately restricting access to it."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a18"]
evidence:
  - atom: "a18"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa6-unrestricted"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api6-flows.txt"
    quote: "An API Endpoint is vulnerable if it exposes a sensitive business flow, without\nappropriately restricting the access to it."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa6-unrestricted"
superseded_by: "owasp-sensitive-flow-excess"
---

## Statement

API6:2023: an endpoint is vulnerable if it exposes a sensitive business flow without appropriately restricting access to it.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
