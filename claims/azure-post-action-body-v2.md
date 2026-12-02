---
id: "azure-post-action-body-v2"
title: "The Azure guidelines give 200 for a POST Action in the table of codes for methods that com"
object_type: "claim"
status: "active"
statement: "The Azure guidelines give 200 for a POST Action in the table of codes for methods that complete synchronously and successfully, and require a 200 with a body, even one with no properties, so properties can be added later."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["f-02"]
evidence:
  - atom: "f-02"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-microsoft-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    quote: "**DO** adhere to the return codes in the following table when the method completes synchronously and is successful:\nMethod | Description | Response Status Code\n-------|-------------|---------------------\nPATCH | Create/Modify the resource with JSON Merge Patch | `200-OK`, `201-Created`\nPUT | Create/Replace the _whole_ resource | `200-OK`, `201-Created`\nPOST | Create new resource (ID set by service) | `201-Created` with URL of created resource\nPOST | Action | `200-OK`\nGET | Read (i.e. list) a resource collection | `200-OK`\nGET | Read the resource | `200-OK`\nDELETE | Remove the resource | `204-No Content`\\; avoid `404-Not Found`\n:white_check_mark: **DO** return status code `202-Accepted` and follow the guidance in [Long-Running Operations & Jobs](#long-running-operations--jobs) when a PUT, POST, or DELETE method completes asynchronously.\n:white_check_mark: **DO** treat method names as case sensitive and should always be in uppercase\n:white_check_mark: **DO** return the state of the resource after a PUT, PATCH, POST, or GET operation with a `200-OK` or `201-Created`.\n:white_check_mark: **DO** return a `204-No Content` without a resource/body for a DELETE operation (even if the URL identifies a resource that does not exist; do not return `404-Not Found`)\n:white_check_mark: **DO** return a `200-OK` from a POST Action. Include a body in the response, even if it has not properties, to allow properties to be added in the future if needed."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-microsoft-api-guidelines"
---

## Statement

The Azure guidelines give 200 for a POST Action in the table of codes for methods that complete synchronously and successfully, and require a 200 with a body, even one with no properties, so properties can be added later.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
