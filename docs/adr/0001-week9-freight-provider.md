# ADR-0001: Source-neutral freight provider after MVP freeze

## Status

Accepted for Week 9 implementation; tracked by [issue #26](https://github.com/GOGSIM/freight-disruption-radar/issues/26).

## Context

The Week 8 synthetic MVP is frozen. FAF normalization currently exposes source columns in its Python record. Eurostat uses different dimensions and has no monetary observation. The existing `/api/v1/data-packs` route already has a frozen response shape.

## Decision

Both adapters use `FreightProvider` and a source-neutral `FreightFlow`. Source-specific parsing stays in each adapter. FAF staging serialization preserves the Week 3 JSON. Eurostat v0 consumes a pinned local JSON-stat 2.0 extract, stores source codes without pretending they are canonical, and remains a planned data pack until a graph and Week 10 mapping exist. The public pack response and route/ML APIs do not change.

## Alternatives considered

- Reuse FAF column names for Eurostat: rejected because it leaks one source into the common contract.
- Change the frozen API and DB schema in Week 9: rejected because the existing schema supports nullable monetary value and release-scoped commodity mappings.
- Fetch the current Eurostat API response on each run: rejected because the service does not preserve historical dataset versions and would make reruns irreproducible.

## Consequences

FAF CLI, staging output and MVP endpoints remain compatible. A source byte hash, size and explicit selection identify a Eurostat extract. The teaching JSON-stat fixture is synthetic; no EU production route or model validity is claimed. The new DB-backed MVP screen from PR #23 must keep ML and risk routing disabled until release/calculation identity is verified through those APIs.

## Date

2026-10-27
