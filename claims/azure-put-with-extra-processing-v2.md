---
id: "azure-put-with-extra-processing-v2"
title: "In Azure's create-or-replace pattern with additional long-running processing, DO return 20"
object_type: "claim"
status: "active"
statement: "In Azure's create-or-replace pattern with additional long-running processing, DO return 201 for create or 200 for replace with a representation of the resource from the initial request, DO include an Operation-Id header with the status monitor's ID, and YOU SHOULD include an Operation-Location header with its absolute URL."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-17"]
evidence:
  - atom: "g-17"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return a `201-Created` status code for create or `200-OK` for replace from the initial request with a representation of the resource, if the resource was created or replaced successfully.\n:white_check_mark: **DO** include an `Operation-Id` header in the response with the ID of the status monitor for the operation.\n:ballot_box_with_check: **YOU SHOULD** include an `Operation-Location` header in the response with the absolute URL of the status monitor for the operation."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

In Azure's create-or-replace pattern with additional long-running processing, DO return 201 for create or 200 for replace with a representation of the resource from the initial request, DO include an Operation-Id header with the status monitor's ID, and YOU SHOULD include an Operation-Location header with its absolute URL.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
