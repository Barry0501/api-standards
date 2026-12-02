---
id: "azure-delete-204-even-if-missing"
title: "The Azure guidelines require 204 with no body for DELETE, even when the URL identifies a r"
object_type: "claim"
status: "deprecated"
statement: "The Azure guidelines require 204 with no body for DELETE, even when the URL identifies a resource that does not exist, and not 404."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-36"]
evidence:
  - atom: "r2-36"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return a `204-No Content` without a resource/body for a DELETE operation (even if the URL identifies a resource that does not exist; do not return `404-Not Found`)"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-delete-204-sync-v2"
---

## Statement

The Azure guidelines require 204 with no body for DELETE, even when the URL identifies a resource that does not exist, and not 404.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
