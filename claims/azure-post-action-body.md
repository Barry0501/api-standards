---
id: "azure-post-action-body"
title: "The Azure guidelines require 200 for a successful POST action, with a body even when it ha"
object_type: "claim"
status: "deprecated"
statement: "The Azure guidelines require 200 for a successful POST action, with a body even when it has no properties, so that properties can be added later."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-16"]
evidence:
  - atom: "r2-16"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return a `200-OK` from a POST Action. Include a body in the response, even if it has not properties, to allow properties to be added in the future if needed."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-post-action-body-v2"
---

## Statement

The Azure guidelines require 200 for a successful POST action, with a body even when it has no properties, so that properties can be added later.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
