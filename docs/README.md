# Documentation

[English overview](../README.md) · [Русский обзор](../README-ru.md) · [ML methodology](../README-ML.md)

## Guides and specifications

| Area | Start here |
|---|---|
| Machine learning | [Full ML guide](../README-ML.md), [model card](ml/model-card-dev-mini.md), [target definition](ml/target-definition.md), [EU applicability](ml/week-10-eu-compatibility.md) |
| API | [API guide](api/openapi.md), [geocoding and endpoint policies](api/geocoding.md), [contracts](../contracts/README.md) |
| Data and ETL | [Pinned EU sources](etl/demo-sources.md), [data-pack manifests](../contracts/data-packs/) |
| Database | [Database guide](../database/docs/week-15-database.md), [data dictionary](../database/docs/week-15-data-dictionary.md), [ER diagram](er/README.md) |
| Routing | [Algorithms](routing/algorithms.md), [architecture](routing/cpp-architecture.md), [scenario rehearsal](routing/scenario-rehearsal.md) |
| Operations and verification | [Restore checks](../database/docs/week-14-regression-restore.md), [routing rehearsal](routing/release-rehearsal.md), [source integrity](release/week17-freeze.md) |
| Experiments | [Final routing benchmark](benchmarks/week-16-router.md) and its raw samples; earlier benchmark reports retain their original measurements and methodology |
| UI evidence | [Final visual acceptance](review/pr73-final-participant-3-2026-12-05/a27/acceptance.json) and its referenced screenshots |
| Deployment | [Shared API operations](shared-data-api.md), [self-hosted runner guide](../ops/self-hosted/README.md) |

## Why some versioned filenames remain

Contract versions, data manifests, schema catalogs, freeze inventories, benchmark
samples, and regression fixtures identify actual formats or verified inputs.
They are retained even when their names contain a week number.

In particular, the address evidence under
[`planning/week-17-participant-1-part1`](planning/week-17-participant-1-part1/README.md)
is read by the isolated origin verifier. It is not a current work plan, and its
offline measurements do not replace HTTP/native/live acceptance.

Interim task plans, participant handoffs, repeated review diaries, bootstrap
checklists, obsolete wireframes, and superseded design proposals are available
through Git history instead of the current documentation tree.
