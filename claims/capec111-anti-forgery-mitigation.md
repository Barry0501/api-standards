---
id: "capec111-anti-forgery-mitigation"
title: "CAPEC-111's first listed mitigation is for server code to tell legitimate requests apart f"
object_type: "claim"
status: "active"
statement: "CAPEC-111's first listed mitigation is for server code to tell legitimate requests apart from forged ones, in a way similar to CSRF protection."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-69"]
evidence:
  - atom: "r2-69"
    run: "api-design-261130"
    source: "capec-mitre-org-data-definitions-111-html"
    evidence_uri: "_evidence/api-design-261130/sources/capec-111.txt"
    quote: "Ensure that server side code can differentiate between legitimate requests and forged requests. The solution is similar to protection against Cross Site Request Forger (CSRF),"
link_types:
  - link_type: "supported-by"
    target_id: "capec-mitre-org-data-definitions-111-html"
---

## Statement

CAPEC-111's first listed mitigation is for server code to tell legitimate requests apart from forged ones, in a way similar to CSRF protection.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
