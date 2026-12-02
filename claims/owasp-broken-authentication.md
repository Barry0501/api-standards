---
id: "owasp-broken-authentication"
title: "API2:2023: authentication is often implemented incorrectly, letting attackers compromise t"
object_type: "claim"
status: "active"
statement: "API2:2023: authentication is often implemented incorrectly, letting attackers compromise tokens or take over other users' identities."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a10"]
evidence:
  - atom: "a10"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0x11-t10"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-2023-top10.txt"
    quote: "Authentication mechanisms are often implemented incorrectly, allowing attackers to compromise authentication tokens or to exploit implementation flaws to assume other user's identities temporarily or permanently."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0x11-t10"
---

## Statement

API2:2023: authentication is often implemented incorrectly, letting attackers compromise tokens or take over other users' identities.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
