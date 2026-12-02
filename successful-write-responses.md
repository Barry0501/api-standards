---
id: "successful-write-responses"
title: "Responses to a successful create or replace"
object_type: "guide"
domain: "api-design"
description: "Which status, headers and body a successful create, replace or action returns, according to HTTP and five published guides."
when:
  - "Choosing the status and body of a successful create, replace or action"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    sha256: "38bd397fcc998a4c6b97868f0c6633bdf793435f481986015f646e10e03ed1e7"
  - uri: "_evidence/api-design-261130/sources/aip-133.txt"
    sha256: "6034db4c71c3615e486daf2cf29aa89711776684b9d6f87bbc23ae1e682cd2c7"
  - uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    sha256: "e135266d4aa27cb24771e32dcea6658e9f2ba80b5497aeb42d3e93a544cec23e"
  - uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    sha256: "5d654cc01d40d798f97abda2d22de05637f919abbbbdff7f996284e62e8c17ac"
  - uri: "_evidence/api-design-261130/sources/heroku-full-resources.txt"
    sha256: "13a1207e06b416027ada984bfd70650073827885826ad8a4c23b2db46e271b52"
  - uri: "_evidence/api-design-261130/sources/heroku-readme.txt"
    sha256: "10e96e83df6e8d48c10ec2bae7f83d39eace53d54914abdf425d12e8f94ee499"
  - uri: "_evidence/api-design-261130/sources/stripe-create-customer.txt"
    sha256: "e12f26a302883c16c62a56c5f1f128a234eee4dcd24f9d5f9b68f0d9c16634ea"
link_types:
  - link_type: "cites"
    target_id: "rfc9110-post-201-location-and-representation"
  - link_type: "cites"
    target_id: "rfc9110-201-primary-resource-of-request"
  - link_type: "cites"
    target_id: "rfc9110-location-201-primary-resource"
  - link_type: "cites"
    target_id: "rfc9110-put-create-201"
  - link_type: "cites"
    target_id: "rfc9110-put-existing-200-or-204"
  - link_type: "cites"
    target_id: "rfc9110-put-validator-only-untransformed"
  - link_type: "cites"
    target_id: "rfc9110-200-content-by-method"
  - link_type: "cites"
    target_id: "rfc9110-204-no-content"
  - link_type: "cites"
    target_id: "rfc9110-content-location-new-representation"
  - link_type: "cites"
    target_id: "rfc9110-content-location-201-matches-location"
  - link_type: "cites"
    target_id: "aip133-create-response-is-resource-v2"
  - link_type: "cites"
    target_id: "azure-guidelines-data-plane-scope"
  - link_type: "cites"
    target_id: "azure-sync-post-create-201-url"
  - link_type: "cites"
    target_id: "azure-write-returns-resource-state-v2"
  - link_type: "cites"
    target_id: "azure-post-action-body-v2"
  - link_type: "cites"
    target_id: "jsonapi-create-201-primary-data"
  - link_type: "cites"
    target_id: "jsonapi-create-unchanged-204-allowed-v3"
  - link_type: "cites"
    target_id: "heroku-full-resource-v2"
  - link_type: "cites"
    target_id: "heroku-guide-provenance"
  - link_type: "cites"
    target_id: "stripe-create-returns-customer-object"
---

## Purpose

Collect what frozen sources say a successful create, replace or action should return.

## When to Use / When NOT

Use it when choosing the success status, headers and body of a write. Delete and asynchronous work are in the guide on delete and asynchronous responses; letting the client choose the body is in the guide on return preferences. Only the RFC is a protocol standard. The other sources are one organisation's or one format's conventions.

## Source Editions

All pages named here were frozen on 2026-12-01 (UTC), except the Heroku repository README (2026-12-02), unless a row says otherwise. Most claims rest on one quotation; a claim with several lists each in its evidence.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| RFC 9110 | June 2022; frozen 2026-11-30. The errata page frozen that day cites none of the sections used here (8.7, 9.3.3 to 9.3.5, 10.2.2, 15.3). The RFC record was not re-fetched in round 2 | HTTP semantics |
| AIP-133 | Approved; created 2019-01-23; latest changelog entry 2025-10-03 | Create for RPCs, with protobuf types |
| Azure REST API Guidelines | Repository commit 1c58ca7f | Azure data-plane APIs; the page sends management-plane (ARM) APIs to a separate contract |
| JSON:API | Page states the latest version is 1.1 | APIs that use the JSON:API media type |
| HTTP API Design Guide (Heroku) | Commit 5fd8c92f. The page does not name Heroku; the frozen repository README says the guide was extracted from work on the Heroku Platform API. No date is shown in the frozen files | A practitioner guide |
| Stripe API reference, create a customer | Page showed API version 2026-11-18.endive | One endpoint of one product |

## Core Knowledge Content

### What does HTTP require or recommend for a create?

- When a successful POST creates resources, the origin server SHOULD send 201 with a Location header identifying the primary resource, and a representation that describes the status of the request and refers to the new resources.
<!-- ease:claim id=rfc9110-post-201-location-and-representation -->
- The primary resource created by the request of a 201 is identified by Location, or by the target URI when there is no Location.
<!-- ease:claim id=rfc9110-201-primary-resource-of-request -->
- In a 201, Location refers to the primary resource created.
<!-- ease:claim id=rfc9110-location-201-primary-resource -->
- A PUT that creates a representation where there was none MUST be answered with 201.
<!-- ease:claim id=rfc9110-put-create-201 -->

### What does HTTP say about replace, bodies and validators?

- A PUT that successfully modifies an existing representation MUST be answered with 200 or 204.
<!-- ease:claim id=rfc9110-put-existing-200-or-204 -->
- A successful PUT response MUST NOT carry a validator such as ETag unless the submitted representation was saved without transformation and the validator reflects it.
<!-- ease:claim id=rfc9110-put-validator-only-untransformed -->
- In a 200 response, the content for POST is the status of, or results obtained from, the action; for PUT and DELETE it is the status of the action.
<!-- ease:claim id=rfc9110-200-content-by-method -->
- A 204 cannot contain content.
<!-- ease:claim id=rfc9110-204-no-content -->

### How can a response say its body is the resource?

- After a state-changing request, a 2xx Content-Location equal to the target URI implies that the body is the new representation of that resource.
<!-- ease:claim id=rfc9110-content-location-new-representation -->
- In a 201, a Content-Location identical to Location indicates that the body is a current representation of the new resource.
<!-- ease:claim id=rfc9110-content-location-201-matches-location -->

Derived: RFC 9110 as quoted here does not require a write to return the full resource. Its recommended 201 body describes status and refers to the new resource, and its 200 content for PUT describes status. Returning the resource is a choice that the guides below make, and Content-Location is a way to say that the body is the resource.

### What do the guides return?

- AIP-133: the response of a Create must be the resource itself; it should be fully populated and must include provided fields unless they are input only or a partial response is justified; a long-running Create must return an Operation that resolves to the resource.
<!-- ease:claim id=aip133-create-response-is-resource-v2 -->
- Azure applies to data-plane APIs.
<!-- ease:claim id=azure-guidelines-data-plane-scope -->
- Azure: when a method completes synchronously and successfully, a POST that creates a resource with a service-set ID returns 201 with the URL of the resource.
<!-- ease:claim id=azure-sync-post-create-201-url -->
- Azure: a PUT, POST or DELETE that completes asynchronously DO return 202 and follow its long-running guidance; separately, DO return the resource state is returned with 200 or 201 after a PUT, PATCH, POST or GET.
<!-- ease:claim id=azure-write-returns-resource-state-v2 -->
- Azure: a POST Action that completes synchronously returns 200 with a body, even an empty-property one, so that properties can be added.
<!-- ease:claim id=azure-post-action-body-v2 -->
- JSON:API: when the server changes the created resource, for example by assigning an id, it MUST return 201 with the resource as primary data.
<!-- ease:claim id=jsonapi-create-201-primary-data -->
- JSON:API: when the server does not change the created resource in any way (for example, by assigning an id or createdAt attribute), it MAY return 201 with a document that has no primary data, and MUST return either 201 with a response document or 204 with no document; only servers that accept client-generated IDs can avoid assigning an id.
<!-- ease:claim id=jsonapi-create-unchanged-204-allowed-v3 -->
- The Heroku-derived guide: provide the full resource whenever possible, and always on 200 and 201 responses including PUT, PATCH and DELETE.
<!-- ease:claim id=heroku-full-resource-v2 -->
- Its repository README says the guide was extracted from work on the Heroku Platform API.
<!-- ease:claim id=heroku-guide-provenance -->
- Stripe: creating a customer returns a customer object if the call succeeds.
<!-- ease:claim id=stripe-create-returns-customer-object -->

## Failure Modes (Mandatory)

- Sending a validator after a PUT when the server transformed what the client sent.
<!-- ease:claim id=rfc9110-put-validator-only-untransformed -->
- Putting content in a 204.
<!-- ease:claim id=rfc9110-204-no-content -->
- Assuming a 2xx body is the resource when it may only report status.
<!-- ease:claim id=rfc9110-200-content-by-method -->
