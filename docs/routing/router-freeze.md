# W16 router component candidate — participant 2

The [inventory](router-freeze.json) fixes the component bytes for the W16 routing
candidate. It records the source commit/tree, accepted main, pending integrations,
Git blob ID, canonical-byte SHA-256 and size of every scoped file. The exact policy
is `SCOPES` in [the read-only checker](../../scripts/verify_router_freeze.py).
Git canonical bytes make LF/CRLF checkouts comparable; this is not a binary hash.

**Status: component candidate.** Accepted main is now
`220b74799495bf693ca362659ddcd9bec274bcc2`, including #59, #61, #63, #64 and #66.
Participant 2 reviewed the three frozen-scope changes introduced by #66:
the Python lock/Numba startup fix (`pyproject.toml`, `uv.lock`) and PostgreSQL TCP
readiness fix (`compose.yml`). A fresh locked Python 3.11 installation, ML imports,
independent model reproduction and the combined unit suite passed. The
[integration audit](../planning/week-16-participant-2-report.md#integration-audit--22-november-2026-after-66)
records the evidence and remaining shared acceptance conditions.
No code integration remains pending. The 86-file fingerprint is
`a7e288e4e630860c3de19b4c21e8719db9f14ddef97a00c43e2372281178823c`;
the historical benchmark revisions, inputs, raw results and binary identities
retain their original values.
Integrity success does not approve a release, UI integration, scientific model,
backup or tag. The [report](../planning/week-16-participant-2-report.md) records
the exact audited heads and evidence; update the inventory only after review.

## Frozen behavior and inputs

| Area | Accepted behavior |
|---|---|
| Core / pybind / adapter | Directed C++20 graph; physical production default Dijkstra; A* remains explicitly callable. Search receives request-owned risk/overlay state, reads shared graph through const interfaces. Construction mutators are not live graph edits. |
| Objective / precedence | Physical shortest or sum `distance_m * (1 + lambda * effective_risk)`. Blocked excludes transition; otherwise manual (including 0), model, base. No Python replacement search. |
| Identity / result | Canonical signed int64 IDs as REST strings; graph/network/model/batch/request/scenario context preserved. Saved result GET reads the same immutable result; workspace URL recomputes a new one. |
| Shape / errors | Zero route: zero distance/risk, empty edges, null geometry. Unreachable has no route/segments. Unknown/context/unavailable errors remain explicit. |
| dev-mini | `dev-mini-v1`, network release 1, 6 nodes / 12 directed edges. Synthetic ML demonstration only. |
| Houston | `osm-houston-downtown-20261012`, pinned manifest/CSV and 1082.754 m control. Road correctness is separate from real Houston ML scientific acceptance. |
| Full EU | `eu-osm-corridor-20261108-56f41ba47f7c-v2`, network release 2026110803, 148844 states / 162787 directed transitions; neutral origin / all arrival targets, static turn restrictions, policy `osm-motor-vehicle-major-roads-v2`. |
| EU scope | Shortest and directed-transition blocking available; this is not physical road closure across every turn-state transition. EU risk inference remains HTTP 503; no US overlay on EU. |

EU archive, [release](../../data/packs/eu-nl-de-be-2024/routing/release.json), source
and six controls are included. Materialization verifies the archive and extracted
files; its generated manifest, nodes, edges and turn-state hashes appear in each
new [benchmark](../benchmarks/week-16-router.md). The inventory also covers build
configuration, contracts/OpenAPI, routing controllers, adapter/loader, driver,
lockfiles and existing API image/Compose inputs. No schema or contract is changed.

The W15 map/point-picking and Scenario presentation changes are inherited from
accepted main. Workflow files and evidence docs
are reviewed separately; the inventory cannot hash itself. Existing W14 oracle
and new W16 consumer scripts are included so a changed check cannot silently pass.

## Check and reproduce

From the repository root, with Git and Python 3.11–3.13:

```sh
python -m scripts.verify_router_freeze --check docs/routing/router-freeze.json
```

The check is read-only and catches changed, added or missing scoped files,
including staged changes hidden by a restored working file and staged removals.
It runs in the existing repository-sanity job. The stricter integration condition
also checks that the reviewed inventory has no pending code integrations:

```sh
python -m scripts.verify_router_freeze --check docs/routing/router-freeze.json --require-integrated
```

That condition alone does not verify reviews, tag, scientific validity or shared
DoD. After integration, obtain fresh main/PR heads, inspect all deltas, rebuild
and rerun affected checks before recapturing from a committed runtime tree:

```sh
python -m scripts.verify_router_freeze --capture docs/routing/router-freeze.json --accepted-main FULL_MAIN_SHA
```

Use repeated `--pending-pr NUMBER:FULL_HEAD_SHA` for any remaining dependency.
Never clear pending entries just to make a gate green. The final report separates
component-source, clean measured-code, evidence commit and CI checkout merge SHA.

## Build and exception policy

Fresh W16 optimized Windows build and all CTest results are in the report. Each
benchmark records actual imported native SHA, compiler, Release/NDEBUG, Python,
OS and inputs. Fresh Linux image/restore evidence records its own native SHA and
build metadata. Linux API image defaults are not presented as Release performance
measurements. Cross-platform binary hashes are expected to differ.

Only reproduced correctness/startup defects justify an exception. Add a
regression, keep the change minimal and get a new review. Native/config/input/
driver changes invalidate the affected timings and require a new final run;
documentation-only updates do not rewrite the measured revision. Do not change
default algorithm, graph layout, API/DDL/ML scope, lockfiles or Compose for freeze.
Participant 3 owns tag/Backend-ML freeze and clean startup; participant 1 owns DB
freeze and SQL/map analytics. No tag or production migration is created here.
