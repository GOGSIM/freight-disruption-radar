# Week 10 — participant №2

Tracking: #34, PR #35, branch `konash/week-10-participant-2-eu-routing`.
W9 PR #33 is merged. W10 includes current main `32438cf`, including accepted
participant №1 EU API/UI, with all additions preserved during conflict resolution.
No feature PR is merged into main by this delivery.

| README requirement | Delivery | Evidence |
|---|---|---|
| EU OSM graph | Real, versioned major-road graph; offline archive/materializer; optional registration | v2: 148,844 states / 162,787 transitions; pinned source and normalized file checksums |
| Rotterdam/Ruhr/Frankfurt correctness | Same coordinate endpoints through native and REST; all six directions | Dijkstra/A* equality, physical ordered geometry/distance, independent audit of 4,363 OSM relations |
| Performance smoke | Release native/pybind benchmark on full v2, 30 samples after 3 warmups | `docs/benchmarks/week-10-eu-router.md`; no machine-dependent CI time threshold |

The existing REST fields, GraphSnapshot arrays, database schema and frontend are
retained. Native destination-set methods are additive and use the same search
engine. Existing scalar methods and strict signed-int64 validation are preserved.
EU ML/safest remains explicitly unavailable; US context/overlays are not borrowed.
The scenario validator stays strict; no scenario execution is added.

## Corrections from GOGSIM review

- Coordinate origins start at a neutral state with no invented incoming manoeuvre.
  The first arc consumes a real road segment and its full physical length.
- Coordinate destinations accept all states of the selected physical OSM node.
  One native search selects the cheapest reachable arrival. Distinct physical
  nodes at the same coordinates are not merged. Explicit node IDs address exact states.
- Via-way restrictions match actual incoming/via directed segments and physical
  entry/exit junctions. An unrelated junction on the same way stays legal; same-way
  continuations cannot bypass an `only_*` instruction. A mandatory continuation
  outside the retained road profile cannot silently turn into another major road.
- The independent route auditor uses original relation member geometry, separate
  from the compiler. Negative cases exercise prohibited paths on an unrestricted
  graph so a mistaken compiler cannot validate itself.
- Ambiguous via-way boundaries (multiple entry, intermediate or exit junctions)
  fail compilation before publication and fail the independent audit. Both no/only
  rules have two-intersection regressions, including raw member geometry and
  contracted-edge fallback. None of the pinned 189 applicable via-way relations
  is ambiguous; the published v2 graph bytes stay unchanged.
- The map uses coordinate EU presets. Its form accepts node IDs or `lat, lon`
  and preserves the endpoint type across selection and submission.

Version/policy/release IDs are bumped: full `*-v2` / `2026110803`, sample `*-v2` /
`2026110804`. Raw source bytes and timestamp remain unchanged. The normalized
archive is 22,975,930 bytes with a 25 MB package limit; added neutral starts and
first-segment transitions account for the larger artifact. Raw 70 MB OSM input
remains ignored. Materialization requires a new directory for a different version.
The offline sample contains 25 states /23 transitions from 12 actual road segments.

Frankfurt uses the retained-road approach (50.1284144, 8.5905859). Its former
approximate point selects a disconnected part of the limited road profile; a
REST regression requires 404 rather than snapping to a farther working component.
All six documented control requests are independently audited and routable.

## Verification and remaining team dependencies

Release C++: 49 CTest cases pass, including exhaustive target-set comparison with
single-target queries. Python tests cover nonlinear intersections, multiple
arrivals, neutral starts, signed IDs, invalid sidecars, zero/unreachable results,
source selection and readiness. Native CI explicitly runs the new endpoint suite.
Docker CI runs the packaged graph through REST; DB CI checks rollback-only sample
persistence/immutability/ordered geometry. Frontend checks cover coordinate form
round-tripping, existing routing/overlays and build packaging. Exact final heads,
test totals and CI run URLs are recorded in PR #35.

The graph is a representative static motorcar major-road POC, not full HGV
navigation or an observed 2024 Eurostat trip. No new core migration, Eurostat/GDACS
ETL, EU ML model, country-level connector/OD assignment or EU chart is implemented
as participant №2 work. PR #30's published ETL fixes, validated EU impact/model
features and persistent connector policy identity remain separate team gates.
Local PostgreSQL/Docker are unavailable; skipped DB/ML checks are not counted as
local passes. Artifact provenance, ODbL attribution and launch/rebuild commands:
`data/packs/eu-nl-de-be-2024/routing/README.md`.
