---
id: "azure-sync-post-create-201-url"
title: "The Azure guidelines require, for a method that completes synchronously and successfully, "
object_type: "claim"
status: "active"
statement: "The Azure guidelines require, for a method that completes synchronously and successfully, the listed return codes, including 201 Created with the URL of the created resource for a POST that creates a resource with a service-set ID."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-14"]
evidence:
  - atom: "r3-14"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** adhere to the return codes in the following table when the method completes synchronously and is successful:\nMethod | Description | Response Status Code\n-------|-------------|---------------------\nPATCH | Create/Modify the resource with JSON Merge Patch | `200-OK`, `201-Created`\nPUT | Create/Replace the _whole_ resource | `200-OK`, `201-Created`\nPOST | Create new resource (ID set by service) | `201-Created` with URL of created resource"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines require, for a method that completes synchronously and successfully, the listed return codes, including 201 Created with the URL of the created resource for a POST that creates a resource with a service-set ID.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
