---
id: "delete-missing-resource-conflict"
title: "AIP-135 says deleting a resource that did not exist should send NOT_FOUND, which conflicts"
object_type: "claim"
status: "deprecated"
statement: "AIP-135 says deleting a resource that did not exist should send NOT_FOUND, which conflicts with the Azure rule to answer 204 and not 404."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["r2-37"]
evidence:
  - atom: "r2-37"
    run: "api-design-261130"
    source: "google-aip-dev-135"
    evidence_uri: "_evidence/api-design-261130/sources/aip-135.txt"
    quote: "The Delete method should succeed if and only if a resource was present and\nwas successfully deleted. If the resource did not exist, the method should\nsend a NOT_FOUND error."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-135"
  - link_type: "contradicts"
    target_id: "azure-delete-204-even-if-missing"
resolution: "Both stand as different organisations' conventions: AIP-135 for Google RPCs (NOT_FOUND unless allow_missing), Azure for Azure services (204, not 404). The RFC 9110 text on successful DELETE statuses quoted by the pack does not settle it. The pack picks no winner; an API standard has to choose one."
superseded_by: "delete-missing-resource-conflict-v2"
---

## Statement

AIP-135 says deleting a resource that did not exist should send NOT_FOUND, which conflicts with the Azure rule to answer 204 and not 404.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
