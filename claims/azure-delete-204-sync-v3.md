---
id: "azure-delete-204-sync-v3"
title: "The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously and 2"
object_type: "claim"
status: "active"
statement: "The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously and 204 with no body for a DELETE, even if the URL identifies a resource that does not exist (not 404); separately, a caller without access gets 403, or 404 when a 403 would leak the resource's existence."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-18"]
evidence:
  - atom: "g-18"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** return status code `202-Accepted` and follow the guidance in [Long-Running Operations & Jobs](#long-running-operations--jobs) when a PUT, POST, or DELETE method completes asynchronously.\n:white_check_mark: **DO** treat method names as case sensitive and should always be in uppercase\n:white_check_mark: **DO** return the state of the resource after a PUT, PATCH, POST, or GET operation with a `200-OK` or `201-Created`.\n:white_check_mark: **DO** return a `204-No Content` without a resource/body for a DELETE operation (even if the URL identifies a resource that does not exist; do not return `404-Not Found`)\n:white_check_mark: **DO** return a `200-OK` from a POST Action. Include a body in the response, even if it has not properties, to allow properties to be added in the future if needed.\n:white_check_mark: **DO** return a `403-Forbidden` when the user does not have access to the resource _unless_ this would leak information about the existence of the resource that should not be revealed for security/privacy reasons, in which case the response should be `404-Not Found`."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines require 202 when a PUT, POST or DELETE completes asynchronously and 204 with no body for a DELETE, even if the URL identifies a resource that does not exist (not 404); separately, a caller without access gets 403, or 404 when a 403 would leak the resource's existence.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
