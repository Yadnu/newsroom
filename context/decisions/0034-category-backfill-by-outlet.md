---
id: "0034"
title: Older sources get a category from their outlet when the outlet's feeds agree
status: accepted
date: 2026-12-05
nodes: [reporter, press]
---

# 0034: Older sources get a category from their outlet when the outlet's feeds agree

## Context

Decision 0030 left sources ingested before task 9.5, and no longer in a feed, with a NULL category, so their
stories showed under All only. On 2026-12-05 the live database had 473 such sources.

## Decision

- `reporter.backfill_categories()` maps each outlet whose configured feeds all name one category to that
  category, and sets it on that outlet's sources whose category is NULL. A category already set is never changed.
- Outlets with feeds in two categories (Ars Technica: Tech and AI) are skipped: a row does not record its feed.
- It runs in every `ingest_job`, after ingest. It touches only NULL rows, so it is idempotent and cheap after the
  first run, and it also covers a feed added later for an outlet that has older sources.

## Alternatives considered

- A one-off Alembic data migration: the outlet-to-category map lives in settings, not in the schema, and would
  be frozen at migration time.
- Taking the majority category for mixed outlets: would guess wrong for a predictable share of Ars Technica rows.

## Consequences

A rolled-back dry run on the live database would set 451 of 473 rows. The rest are Ars Technica and outlets that
are in no feed (live search results use the domain as outlet); they stay under All.
