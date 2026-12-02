---
id: "azure-put-with-extra-processing-201"
title: "In Azure's pattern for a create or replace with additional long-running processing, the in"
object_type: "claim"
status: "deprecated"
statement: "In Azure's pattern for a create or replace with additional long-running processing, the initial request returns 201 for create or 200 for replace with a representation of the resource, if it was created or replaced successfully."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-41"]
evidence:
  - atom: "r2-41"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return a `201-Created` status code for create or `200-OK` for replace from the initial request with a representation of the resource, if the resource was created or replaced successfully."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-put-with-extra-processing-v2"
---

## Statement

In Azure's pattern for a create or replace with additional long-running processing, the initial request returns 201 for create or 200 for replace with a representation of the resource, if it was created or replaced successfully.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
