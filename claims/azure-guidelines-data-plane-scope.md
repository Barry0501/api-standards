---
id: "azure-guidelines-data-plane-scope"
title: "The Azure guidelines apply to Azure service teams implementing data plane APIs; management"
object_type: "claim"
status: "active"
statement: "The Azure guidelines apply to Azure service teams implementing data plane APIs; management plane (ARM) APIs are referred to a separate Resource Manager contract."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-77", "g-25"]
evidence:
  - atom: "r2-77"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "These guidelines apply to Azure service teams implementing _data plane_ APIs."
  - atom: "g-25"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "*Note: If you are creating a management plane (ARM) API, please refer to the [Azure Resource Manager Resource Provider Contract]"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines apply to Azure service teams implementing data plane APIs; management plane (ARM) APIs are referred to a separate Resource Manager contract.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
