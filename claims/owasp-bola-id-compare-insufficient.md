---
id: "owasp-bola-id-compare-insufficient"
title: "Comparing the session user ID with the vulnerable ID parameter is not enough to solve BOLA"
object_type: "claim"
status: "active"
statement: "Comparing the session user ID with the vulnerable ID parameter is not enough to solve BOLA and covers only a small subset of cases."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["a11"]
evidence:
  - atom: "a11"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa1-broken-object"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api1-bola.txt"
    quote: "Comparing the user ID of the current session (e.g. by extracting it from the\nJWT token) with the vulnerable ID parameter isn't a sufficient solution to\nsolve Broken Object Level Authorization (BOLA). This approach could address\nonly a small subset of cases."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa1-broken-object"
---

## Statement

Comparing the session user ID with the vulnerable ID parameter is not enough to solve BOLA and covers only a small subset of cases.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
