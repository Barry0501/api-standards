---
id: "owasp-ssrf"
title: "API7:2023: SSRF occurs when an API fetches a remote resource without validating the user-s"
object_type: "claim"
status: "active"
statement: "API7:2023: SSRF occurs when an API fetches a remote resource without validating the user-supplied URL."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a19"]
evidence:
  - atom: "a19"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa7-server-side"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api7-ssrf.txt"
    quote: "Server-Side Request Forgery (SSRF) flaws occur when an API is fetching a remote\nresource without validating the user-supplied URL."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa7-server-side"
---

## Statement

API7:2023: SSRF occurs when an API fetches a remote resource without validating the user-supplied URL.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
