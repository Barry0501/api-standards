---
id: "delete-missing-resource-conflict-v2"
title: "AIP-135 says that when the caller has permission but the resource does not exist, the serv"
object_type: "claim"
status: "deprecated"
statement: "AIP-135 says that when the caller has permission but the resource does not exist, the service must return NOT_FOUND (HTTP 404) unless allow_missing is true, which conflicts with the Azure rule to answer 204 and not 404."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["r3-06"]
evidence:
  - atom: "r3-06"
    run: "api-design-261130"
    source: "google-aip-dev-135"
    evidence_uri: "_evidence/api-design-261130/sources/aip-135.txt"
    quote: "If the user does have proper permission, but the requested resource does not\nexist, the service must error with NOT_FOUND (HTTP 404) unless\nallow_missing is set to true."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-135"
  - link_type: "contradicts"
    target_id: "azure-delete-204-even-if-missing"
resolution: "Both stand as different organisations' conventions: AIP-135 returns NOT_FOUND (404) for a permitted caller unless allow_missing is true; Azure's data-plane guidelines answer 204 and not 404. The RFC 9110 DELETE text in the pack does not settle it. The pack picks no winner."
superseded_by: "delete-missing-resource-conflict-v3"
---

## Statement

AIP-135 says that when the caller has permission but the resource does not exist, the service must return NOT_FOUND (HTTP 404) unless allow_missing is true, which conflicts with the Azure rule to answer 204 and not 404.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
