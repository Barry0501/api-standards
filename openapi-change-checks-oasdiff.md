---
id: "openapi-change-checks-oasdiff"
title: "Checking OpenAPI changes with oasdiff"
object_type: "guide"
domain: "api-design"
description: "What oasdiff says it detects, against which contract it judges, and which settings change its results."
when:
  - "Relying on oasdiff to find breaking changes"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/oasdiff-readme.txt"
    sha256: "009d44ae430ac69d65a0c65f06e86f772e1728c5c125bfeafdca51a58621806f"
  - uri: "_evidence/api-design-261130/sources/oasdiff-what-is-breaking.txt"
    sha256: "2dbc79363c27f048c3641b87da302f2055b7001053e2f0eb1bb63483048fc596"
link_types:
  - link_type: "cites"
    target_id: "oasdiff-detects-breaking-changes-v7"
  - link_type: "cites"
    target_id: "oasdiff-judges-declared-contract-v4"
  - link_type: "cites"
    target_id: "oasdiff-filter-endpoints"
---

## Purpose

Collect what the frozen oasdiff documents say about its checks.

## When to Use / When NOT

Use it when deciding how far to rely on an oasdiff run. oasdiff was not run for this pack, and its list of checks was not frozen.

## Source Editions

Pages were frozen on 2026-12-01 or 2026-12-02 (UTC) unless a row says otherwise. Claims first made in earlier runs were re-checked against the new captures.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| oasdiff README and What is breaking | Repository commit 862cbd4c; no supersession marker on the pages | oasdiff |

## Core Knowledge Content

### What does it judge?

- It describes itself as a command-line tool to compare and detect breaking changes in OpenAPI specs, and lists ways to change what a run reports: raise, lower or disable a check, ignore accepted changes, exclude kinds of changes, opt in to tracking x-* extensions, and exclude specific extension names.
<!-- ease:claim id=oasdiff-detects-breaking-changes-v7 -->
- It can narrow the diff to a subset of endpoints.
<!-- ease:claim id=oasdiff-filter-endpoints -->
- It judges against the declared contract, not what a server accepts; WARN is reserved for definitions that lack the information to decide, and is not used for changes that break some setups and not others, which are errors.
<!-- ease:claim id=oasdiff-judges-declared-contract-v4 -->

Derived: a clean oasdiff run shows only that no configured check reported a breaking change. Checks may be disabled or have their severity changed, changes ignored or excluded, extension changes go unreported unless tracking is opted in, or the diff narrowed to a subset of endpoints, and it does not show that the server behaves as declared.

## Failure Modes (Mandatory)

- Treating a passing run as proof when checks were disabled or severities lowered, changes ignored or kinds excluded.
<!-- ease:claim id=oasdiff-detects-breaking-changes-v7 -->
- Reading a run that was narrowed to a subset of endpoints as covering the whole API.
<!-- ease:claim id=oasdiff-filter-endpoints -->
- Expecting a check on behaviour the OpenAPI definition does not declare.
<!-- ease:claim id=oasdiff-judges-declared-contract-v4 -->
