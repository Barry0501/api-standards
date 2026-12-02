---
id: "zalando-events-pubsub-scope-r2"
title: "Zalando says what distinguishes events is asynchronous publish-subscribe delivery, but the"
object_type: "claim"
status: "active"
statement: "Zalando says what distinguishes events is asynchronous publish-subscribe delivery, but they could also be made available through a REST API, such as a search request or paginated feed."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p22", "b3-p22"]
evidence:
  - atom: "p22"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "What distinguishes events from other kinds of data is the delivery style\nused, asynchronous publish-subscribe messaging. But there is no reason\nwhy they could not be made available using a REST API, for example via a\nsearch request or as a paginated feed"
  - atom: "b3-p22"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "What distinguishes events from other kinds of data is the delivery style\nused, asynchronous publish-subscribe messaging. But there is no reason\nwhy they could not be made available using a REST API, for example via a\nsearch request or as a paginated feed"
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando says what distinguishes events is asynchronous publish-subscribe delivery, but they could also be made available through a REST API, such as a search request or paginated feed.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
