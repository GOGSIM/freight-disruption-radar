# Week 10 — participant №2

Tracking: #34. Depends on Week 9 PR #33. Separate branch
`konash/week-10-participant-2-eu-routing`; no main merge is performed.
The request to implement both weeks in one task supersedes the plan's sequential
waiting rule: W10 is a dependent PR against W9, then retargeted after W9 squash.

| README requirement | Delivery | Acceptance evidence |
|---|---|---|
| EU OSM graph | Pinned real major-road graph; normalized archive + materializer; optional runtime registration | 77,262 state nodes / 84,654 physical directed transitions; source/file/archive checksums and independent release metadata |
| Rotterdam/Ruhr/Frankfurt correctness | Rotterdam, Duisburg/Ruhr, Frankfurt am Main approach points, all six directions | Native Dijkstra/A*, ordered edge/physical geometry audit, pinned distances, 4,363 original restriction relations audited |
| Performance smoke | Release pybind/native measurements on full graph, deterministic offline tests | `docs/benchmarks/week-10-eu-router.md`; no machine-dependent CI latency threshold |

The same public routes API, C++ engine, core DB schema and existing map remain.
The map accepts shortest-only requests, routes the selected ready pack, validates
signed IDs and clears stale state. EU never borrows US risk context or unscoped
US hazard/freight overlays. Safest/model probabilities remain unavailable.
The scenario risk validator stays strict; no scenario execution was added.

Static turn-history compilation in the OSM producer is necessary for actual
correctness: the first plain node graph violated a via-way relation. Neither
deleting that relation nor fabricating connector distances was accepted. All
stored edge distances/geometry remain physical; read the release README for the
explicit motor-vehicle profile and limitations, including derived state IDs.

Artifact acquisition and deployment commands, license, source SHA and the small
sample/full-graph distinction are in
`data/packs/eu-nl-de-be-2024/routing/README.md`.
The bounded normalized archive is committed to provide a real offline clean start;
the original 70 MB raw source remains ignored. This documented refinement removes
the plan's dependency on unconfigured external artifact storage.

Local Python/native suite: 188 passed /71 skipped before final review refinements;
Release C++ build succeeds, original 48 CTest checks remain applicable. Frontend:
85 passed, build and syntax checks passed. Ruff covers all new Python modules.
Final exact-head CI and compatibility outcomes are recorded on the PR.
Local Docker/PostgreSQL are unavailable; CI explicitly checks EU snapshot repeat
loading/immutability/ordered PostGIS geometry with rollback, and the packaged graph
through TestClient inside the API image. Skipped local DB checks are not claimed
as passed. Browser checks use the actual static build and local Release API.

Team gates remain separate: #30 Decimal/float and geometry idempotency reviews,
accepted Eurostat/GDACС/GISCO integration, and persisted connector policy_version.
No DB migration, ETL/ML rewrite, EU charts or freight-to-road assignment is added.
No assertion that 2024 country-level freight took these 2026 roads is made.

## Final integration verification (8 November 2026)

Synchronized with main `9dc6029` (accepted participant 1 W9, #28). Its source
branch history was also recorded by a normal merge after proving the resulting
tree was identical: this avoids duplicate squash-related conflicts with #31.
No code from the unaccepted #30/#31 was installed into our feature branches.

Combined temporary tree `46c9364f902c4cbbade59b0ffc572d69b7cf3c63`
contains our W9/W10 plus #30 `3b31b8a` and #31 `42d1951` (including #28).
Python/native/OpenAPI: **199 passed, 83 skipped, 44 subtests passed**.
Frontend: **97 passed**. Skips require DB/ML extras; this combined run does not
claim full PostgreSQL/Compose acceptance of the two unaccepted PRs.
Own synchronized frontend: **93 passed**, syntax checks and production build pass.
The EU snapshot DB integration and packaged-release tests pass in GitHub jobs;
final run URLs and exact heads are kept in PR #35.

Actual browser checks used the complete Release graph: Rotterdam→Frankfurt,
same-node zero result, return from another page and reload. The final path is
456,831.175 m; EU overlays/model remain explicitly unavailable. Visual checking
also corrected the inherited checkbox input width for the new node-ID fields.

All six participant 2 requirements across W9/W10 have implementation and tests;
the pending merge dependency is W9 PR #33. PR #35 targets that branch so its file
diff contains only W10. After the owner's squash merge, retarget/recheck against
the accepted main before merging W10.

The W9 review fixes are propagated by a normal merge: auto geometry now follows
the manifest's per-pack source (file by default), and native readiness covers all
configured graphs using their actual node IDs. The EU offline REST regression runs
in auto mode with an unrelated DATABASE_URL and fails if a road-geometry DB reader
is called; the full EU release also runs in auto mode. Local post-review results:
**210 Python/native/OpenAPI passed, 74 skipped, 44 subtests**, **93 frontend passed**,
Ruff and diff checks pass. Local skipped DB/ML checks remain unverified locally.
