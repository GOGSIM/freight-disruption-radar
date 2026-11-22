# W15 — participant 2 delivery and acceptance

18 November 2026, Europe/Moscow. Issue
[#60](https://github.com/GOGSIM/freight-disruption-radar/issues/60).
Independent branch `konash/week-15-participant-2-documentation-rehearsal` from
main `124cc7443d22cdcff2737bf78d61e076d92f6eb7`; W14 is already merged.

## Methodical assignment and scope

| README W15 №2 | Delivered artifact / verification |
|---|---|
| C++ architecture docs | [Architecture](../routing/cpp-architecture.md), ownership/lifetimes, module/request diagrams and [build index](../../cpp-router/README.md) |
| Algorithm explanation | [Common kernel](../routing/algorithms.md), scaled A*, target sets, effective risks, metrics/numerics, statuses and manually calculated fixture example |
| Benchmark tables | [W15 methodology and evidence](../benchmarks/week-15-router.md), fresh optimized EU/dev-mini raw runs and independent recalculation |
| Scenario UX polish | Explicit save/compute/open states, physical units, zero/unavailable labels, status/focus/table accessibility and scoped mobile layout |
| Shared clean-folder DoD | Real Chromium/Compose rehearsal in existing routing CI; EU analytics bootstrap publication is a separate №3 gate |

Kernel/bindings/algorithms, API/schema/contracts, DDL/migrations, model/ETL,
Compose and lockfiles are unchanged. The Scenario controller remains the single
state source. API values, manual zero, IDs, payloads, cancellation and source
existence gates are preserved. Shortest diagnostics cost uses lambda zero;
same-node geometry stays null. No production default switch or W16 freeze/tag.

## Audit A before implementation

Plan reread against README W15 №2 / DoD / W12 freeze and CONTRIBUTING. Full
analysis and corrected assumptions are in
[plan §14](week-15-participant-2-plan.md#14-повторный-анализ-перед-реализацией--18-ноября-2026).
Main `124cc7443d22cdcff2737bf78d61e076d92f6eb7`; current peers:
#58 `788a1ae8d4b373f94bb83d94787dc614874d7dd1`,
#59 `49861be323e753f60d867133a4f2bfaf7e23f515`.
Initial main↔peers and peer↔peer merge-tree checks are clean. Only main and open
PR heads were fetched, without prune. Original user checkout and volumes remain.

Peer review: #58 approved after catalog/ER/dictionary consistency and actual
CI migrations/SQL evidence (3 DB tests). #59 has a P1: release tag/archive is
unavailable (connected API 404), clean W15 runner rehearsal not executed.
Its existing source/OpenAPI selection passes 6 tests, ordinary CI green; neither
proves the new archive download/startup path. Comments are anchored to exact heads.

## Local verification

- Fresh GCC 16.1.0 C++20 Release/NDEBUG module on Windows x64, Python 3.12.14.
  Actual module path is `build/week15/native/freight_router_py.cp312-win_amd64.pyd`.
- Nonempty CTest discovery, full **61/61** including module import.
- Full Python/API/native/ML: **400 passed, 112 skipped, 44 subtests**.
  Skips require unavailable DB/external environment and are not counted as pass;
  three existing Starlette deprecation warnings remain.
- Production frontend build, typecheck and lint pass; full frontend **169/169**.
  Three initial page regressions and the subsequent immediate-edge-selection
  regression failed before their fixes and pass afterwards.
- Local dependencies were reused. Windows GCC needed Python import-library/DLL
  resolution and optional strip disabled for a Unicode workspace; these are
  local build-environment facts, not portable startup prerequisites. No MSVC claim.
- No local Docker/PostGIS; real browser/persisted checks belong to the fresh CI
  environment, not the Node/HTTP doubles above.

## Fresh measurements

Final clean measured code `6bc92389569772519a19b40ed33ec6f14143ff40`, after
the immediate-edge-selection UX fix. Fresh optimized
native module and the full pinned EU v2 release, 148,844 states / 162,787 transitions.
Two launch orders, 30 samples after three warmups; separate dev-mini control.
All **900 timed calls** passed legality/physical-optimum/risk checks outside timing.
Independent recalculation verified every median/nearest-rank P95 and commit,
binary/driver/input identities. Raw JSON is published with LF, with hashes of
those published bytes in the [tables](../benchmarks/week-15-router.md).

A*/Dijkstra median ratio for the six EU directions across both orders is
0.171–0.796. This does not change the service default or establish an SLA.
Whole-worker peaks around 790 MiB include Python snapshot/audit/native graph;
no adjacency/A* memory improvement is claimed. Original W13 evidence is retained.

## Audit B before first publication (historical candidate)

Main and both open heads were fetched again; unchanged from audit A. Candidate
`f72b28781f6a8b3de91d518a0b4968ae48a018ea` merges cleanly with each of main,
#58 and #59. Sequential combined tree with actual commit parents:
`769a88af2448e2953074b5aa4957cbdeda909190`.

In that combined source tree: **405 Python tests passed, 113 skipped, 44 subtests**;
frontend production build and **168/168** tests pass. Its C++ tree, Scenario
runtime, backend/app and OpenAPI are identical to our checked candidate. The
participant-3 bootstrap sequence fix is retained separately; no production API
or contract collision is found. Every original CI job and named step remains;
the original bootstrap workflow is byte-identical. The two peers add their own
DB-docs/manual-bootstrap workflows without overwriting routing verification.

The four-item README W15 №2 matrix was reread against that candidate's diff.
All local Markdown links (53), YAML and three committed LF raw JSON hashes are
verified. Measured code is `e33e5cd`; `f72b287` publishes only raw/docs evidence.
Subsequent report-only commits do not change measured native/input identities.

Peer reviews: [#58 approval](https://github.com/GOGSIM/freight-disruption-radar/pull/58#pullrequestreview-5949106715),
[#59 P1](https://github.com/GOGSIM/freight-disruption-radar/pull/59#pullrequestreview-5949050739).
Results of the exact published-head CI and downloaded browser/restore artifacts
are recorded in the W15 PR description, linked from Issue #60. Browser/DB checks
are accepted only after that actual run succeeds; local doubles above are separate.

The first published CI attempt exposed an environment issue: `ubuntu-latest`
resolved to Ubuntu 26.04, unsupported by pinned Playwright 1.56.1. The routing
job is pinned to supported Ubuntu 24.04; no check is disabled. This CI-only
correction does not change the measured native source/binary, driver or inputs.
The next real-browser attempt rejected an over-specific test expectation: setting
one manual edge to zero need not move ML safest onto that edge. The gate now
checks its zero/effective/source in physical-shortest trace and unchanged baseline
manual risk. This preserves the contract without prescribing an incorrect safest
path. Failure JSON/screenshot are retained for diagnosis; native/UI runtime is unchanged.
The following browser artifact exposed a real editor UX defect: another EdgeId
left the old blocked/manual controls visible until blur. A pre-fix page regression
reproduced it. Selection now synchronizes on input, before the next checkbox/edit
action. Browser rehearsal asserts both controls and the accumulated override list
before saving the two-exit block. This UI correction is within the planned scope;
fresh measurements are repeated after the final runtime commit.

## Final runtime audit after browser findings

Final runtime/measured candidate `6bc92389569772519a19b40ed33ec6f14143ff40`.
Main and #58/#59 identities above are unchanged; all pairwise merges remain clean.
New sequential combined tree `598472087028110d849a3e73bbfaeb328563f580` retains
all original CI steps and passes frontend **169/169**. Python/ML/ETL/native code
is unchanged since the combined 405-test run; the exact published-head CI repeats
its own gates. All 900 performance calls were rerun after the UI fix and the
raw-backed tables independently recalculated on this final clean candidate.
Final report/raw publication commits do not change runtime, driver or inputs.

## Shared gates and review updates

### Review correction — 20 November 2026

GOGSIM identified that kilometre formatting made 1000 m and 1004 m both appear
as `1 km`. The comparison now consistently shows metres with up to two decimal
places, preserving the existing sub-kilometre precision at every distance.
The page regression reproduced the 1000/1004 collision before the fix and also
checks 999.99 / 1000.01 / 457684.25 m and unchanged API values. Zero/unavailable
semantics remain intact. Main `a903d20d7c25d34fb6e56ebe5cc21d30d94706ee`
(accepted #58) was merged without conflicts. Native source, benchmark driver,
inputs and historical measured evidence above are unchanged; no new performance
measurement is claimed for this presentation-only correction. Current test/CI
and peer-review status is recorded in the PR description after verification.

At the initial 18 November publication, the peer №3 release archive/clean EU
bootstrap, manual assistive-technology and second-person rehearsal, and real
Houston held-out ML acceptance remained separate conditions. Current peer gate
status is updated in the PR description as new evidence arrives; participant-2
delivery cannot declare these completed by proxy.
Our real routing browser rehearsal reuses README Compose and does not depend on
the unpublished EU analytics archive. W14 restore remains an independent check.
