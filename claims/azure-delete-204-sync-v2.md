---
id: "azure-delete-204-sync-v2"
title: "The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously, and "
object_type: "claim"
status: "deprecated"
statement: "The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously, and 204 with no body for a DELETE, even when the URL identifies a resource that does not exist, and not 404."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["d-03"]
evidence:
  - atom: "d-03"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return status code `202-Accepted` and follow the guidance in [Long-Running Operations & Jobs](#long-running-operations--jobs) when a PUT, POST, or DELETE method completes asynchronously.\n:white_check_mark: **DO** treat method names as case sensitive and should always be in uppercase\n:white_check_mark: **DO** return the state of the resource after a PUT, PATCH, POST, or GET operation with a `200-OK` or `201-Created`.\n:white_check_mark: **DO** return a `204-No Content` without a resource/body for a DELETE operation (even if the URL identifies a resource that does not exist; do not return `404-Not Found`)"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
superseded_by: "azure-delete-204-sync-v3"
---

## Statement

The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously, and 204 with no body for a DELETE, even when the URL identifies a resource that does not exist, and not 404.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
