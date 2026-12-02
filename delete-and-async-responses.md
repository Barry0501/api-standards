---
id: "delete-and-async-responses"
title: "Responses to delete and to work that finishes later"
object_type: "guide"
domain: "api-design"
description: "What a successful delete returns, how unfinished work is reported, and where published guides disagree."
when:
  - "Choosing responses for delete or for operations that finish later"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    sha256: "38bd397fcc998a4c6b97868f0c6633bdf793435f481986015f646e10e03ed1e7"
  - uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    sha256: "e1b9a11e08ecbfa66be81fde4a2d7f571863c1ff2ce3444581724f1431d61bb1"
  - uri: "_evidence/api-design-261130/sources/aip-133.txt"
    sha256: "6034db4c71c3615e486daf2cf29aa89711776684b9d6f87bbc23ae1e682cd2c7"
  - uri: "_evidence/api-design-261130/sources/aip-135.txt"
    sha256: "57210bf15030d64d22cc532e7e702057125121334a863c4b07567a56ede78dd5"
  - uri: "_evidence/api-design-261130/sources/aip-151.txt"
    sha256: "aaa8d3a099c989be5816a28d4aa32e09fb8b8e0b18c60852929d3449519c2eb8"
  - uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    sha256: "e135266d4aa27cb24771e32dcea6658e9f2ba80b5497aeb42d3e93a544cec23e"
  - uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    sha256: "5d654cc01d40d798f97abda2d22de05637f919abbbbdff7f996284e62e8c17ac"
  - uri: "_evidence/api-design-261130/sources/heroku-full-resources.txt"
    sha256: "13a1207e06b416027ada984bfd70650073827885826ad8a4c23b2db46e271b52"
link_types:
  - link_type: "cites"
    target_id: "rfc9110-delete-success-statuses"
  - link_type: "cites"
    target_id: "jsonapi-delete-200-or-204"
  - link_type: "cites"
    target_id: "jsonapi-delete-202-pending"
  - link_type: "cites"
    target_id: "jsonapi-delete-404-missing"
  - link_type: "cites"
    target_id: "aip135-delete-response-v2"
  - link_type: "cites"
    target_id: "azure-delete-204-sync-v3"
  - link_type: "cites"
    target_id: "delete-missing-resource-conflict-v3"
  - link_type: "cites"
    target_id: "heroku-full-resource-v2"
  - link_type: "cites"
    target_id: "http-202-noncommittal"
  - link_type: "cites"
    target_id: "rfc9110-202-status-monitor"
  - link_type: "cites"
    target_id: "prefer-respond-async"
  - link_type: "cites"
    target_id: "azure-async-write-202"
  - link_type: "cites"
    target_id: "azure-put-with-extra-processing-v2"
  - link_type: "cites"
    target_id: "azure-delete-lro-202-v2"
  - link_type: "cites"
    target_id: "aip151-should-return-operation"
  - link_type: "cites"
    target_id: "aip151-standard-methods-may-return-operation"
  - link_type: "cites"
    target_id: "aip133-long-running-create-operation"
  - link_type: "cites"
    target_id: "aip135-long-running-delete"
  - link_type: "cites"
    target_id: "aip151-start-errors-immediate"
  - link_type: "cites"
    target_id: "aip151-execution-error-field"
  - link_type: "cites"
    target_id: "long-running-post-create-conflict"
  - link_type: "cites"
    target_id: "aip133-create-verb-post"
---

## Purpose

Collect what frozen sources say about delete responses and asynchronous work, including their disagreements.

## When to Use / When NOT

Use it when designing delete or long-running operations. It does not pick a convention where sources disagree. AIP guidance is for RPCs, and Azure guidance is for Azure services.

## Source Editions

All pages named here were frozen on 2026-12-01 (UTC), except the Heroku repository README (2026-12-02), unless a row says otherwise. Most claims rest on one quotation; a claim with several lists each in its evidence.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| RFC 9110 | June 2022; frozen 2026-11-30. The errata page frozen that day cites none of the sections used here (8.7, 9.3.3 to 9.3.5, 10.2.2, 15.3). The RFC record was not re-fetched in round 2 | HTTP semantics |
| RFC 7240 | June 2014, Proposed Standard; the record shows it is updated by RFC 8144. Errata page: 2 verified (one on header syntax, one editorial), 3 reported but unverified (syntax, an example, section references) and 1 rejected (separators in examples) | The Prefer header |
| AIP-133 | Approved; created 2019-01-23; latest changelog entry 2025-10-03 | Create for RPCs |
| AIP-135 | Approved; created 2019-01-24; latest changelog entry 2024-06-11 | Delete for RPCs |
| AIP-151 | Approved; frozen 2026-11-30; latest changelog entry 2025-02-04 | Long-running RPC methods |
| Azure REST API Guidelines | Repository commit 1c58ca7f | Azure data-plane APIs; the page sends management-plane (ARM) APIs to a separate contract |
| JSON:API | Page states the latest version is 1.1 | APIs that use the JSON:API media type |
| HTTP API Design Guide (Heroku) | Commit 5fd8c92f. The page does not name Heroku; the frozen repository README says the guide was extracted from work on the Heroku Platform API. No date is shown in the frozen files | A practitioner guide |

## Core Knowledge Content

### What does a successful delete return?

- RFC 9110: SHOULD send 202 when not yet enacted, 204 when enacted with nothing more to say, or 200 when enacted with a representation describing the status.
<!-- ease:claim id=rfc9110-delete-success-statuses -->
- JSON:API: 200 with a document, or 204 with none.
<!-- ease:claim id=jsonapi-delete-200-or-204 -->
- JSON:API: 202 when the deletion is accepted but not complete.
<!-- ease:claim id=jsonapi-delete-202-pending -->
- JSON:API: a server SHOULD return 404 when a deletion fails because the resource does not exist.
<!-- ease:claim id=jsonapi-delete-404-missing -->
- AIP-135: the response should be google.protobuf.Empty, or the resource itself if soft deleted; a long-running Delete must return an Operation that resolves to the correct response.
<!-- ease:claim id=aip135-delete-response-v2 -->
- Azure: 202 when the delete completes asynchronously; otherwise 204 with no body, also when the resource does not exist (not 404); a caller without access gets 403, or 404 when a 403 would leak the resource's existence.
<!-- ease:claim id=azure-delete-204-sync-v3 -->

### Where do the guides disagree about delete?

- On a missing resource, AIP-135 says NOT_FOUND (404) for a permitted caller unless allow_missing is true, against Azure's 204 for a synchronous DELETE.
<!-- ease:claim id=delete-missing-resource-conflict-v3 -->
<!-- ease:claim id=azure-delete-204-sync-v3 -->
- On the body, the Heroku-derived guide shows a DELETE answered with 200 and the resource, while Azure answers a synchronous DELETE with 204 and no body. They are listed side by side as two examples; the pack records no conflict between them.
<!-- ease:claim id=heroku-full-resource-v2 -->
<!-- ease:claim id=azure-delete-204-sync-v3 -->

### How is unfinished work reported over HTTP?

- 202 does not promise that the request will be acted on, and HTTP cannot send a later status code.
<!-- ease:claim id=http-202-noncommittal -->
- The 202 representation ought to describe the current status and point to or embed a status monitor.
<!-- ease:claim id=rfc9110-202-status-monitor -->
- A server can honour Prefer: respond-async by returning 202.
<!-- ease:claim id=prefer-respond-async -->
- Azure (data-plane APIs): when PUT, POST or DELETE completes asynchronously, return 202 and follow its long-running guidance.
<!-- ease:claim id=azure-async-write-202 -->
- Azure, create or replace with additional long-running processing: DO return 201 for create or 200 for replace with a representation of the resource, DO include an Operation-Id header, and SHOULD include an Operation-Location header.
<!-- ease:claim id=azure-put-with-extra-processing-v2 -->
- Azure's DELETE LRO pattern and its LRO action on an existing resource pattern: DO return 202 when processing was initiated and SHOULD NOT return any other 2xx from the initial request, even if work already finished. The pack records no rule for an LRO action with no related resource.
<!-- ease:claim id=azure-delete-lro-202-v2 -->

Derived: Azure's general 202 rule and its create-or-replace pattern are read here as covering different cases: in the second, the resource already exists when the response is sent and only extra processing remains. The pack has no quotation in which Azure states this reconciliation.

### How do Google's RPC guides report it?

- Methods that might take significant time should return an Operation.
<!-- ease:claim id=aip151-should-return-operation -->
- Create, Update and Delete may return an Operation whose declared response type is the method's normal one.
<!-- ease:claim id=aip151-standard-methods-may-return-operation -->
- A long-running Create must return an Operation that resolves to the resource.
<!-- ease:claim id=aip133-long-running-create-operation -->
- A long-running Delete must return an Operation that resolves to the correct response.
<!-- ease:claim id=aip135-long-running-delete -->
- Errors that stop an operation from starting are ordinary error responses.
<!-- ease:claim id=aip151-start-errors-immediate -->
- An operation that fails during its execution phase returns its error in the operation's error field.
<!-- ease:claim id=aip151-execution-error-field -->

### Where do they disagree about long-running creation?

- Azure says not to use a long-running POST to create a resource; AIP-133 allows a long-running Create, and requires the HTTP verb of a Create to be POST.
<!-- ease:claim id=long-running-post-create-conflict -->
<!-- ease:claim id=aip133-long-running-create-operation -->
<!-- ease:claim id=aip133-create-verb-post -->

## Failure Modes (Mandatory)

- Treating 202 as proof that the work is done or will happen.
<!-- ease:claim id=http-202-noncommittal -->
- Returning 202 with nothing that tells the client how to follow the request, against what RFC 9110 says the representation ought to do.
<!-- ease:claim id=rfc9110-202-status-monitor -->
- Writing one delete behaviour into a client when the APIs it calls follow different conventions.
<!-- ease:claim id=delete-missing-resource-conflict-v3 -->
