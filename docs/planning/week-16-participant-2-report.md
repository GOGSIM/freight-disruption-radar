# W16 participant 2 — router component candidate

Implementation branch: `konash/week-16-participant-2-router-freeze`.
Issue [#62](https://github.com/GOGSIM/freight-disruption-radar/issues/62).
Source requirements: [README W16](../../README.md), participant 2 and Final DoD;
[detailed plan and audit A](week-16-participant-2-plan.md#12-аудит-a-перед-реализацией--20-ноября-2026).

| Participant 2 requirement | Deliverable / acceptance |
|---|---|
| Router freeze | [Inventory and policy](../routing/router-freeze.md), read-only integrity check and drift regressions. #59/#61/#63/#64/#66 are accepted in main; the 22 November integration audit reviews the three configuration exceptions and records no pending code integration. Shared release acceptance remains separate. |
| Final benchmark | [Fresh W16 raw-backed report](../benchmarks/week-16-router.md); clean measured commit `adbb5d2`, full EU + dev-mini, 30/3, both EU orders. All 900 timed calls passed; independent medians/P95/ratios/hash/memory recalc completed. |
| Shortest/safe/scenario demonstration | [Protocol](../routing/release-rehearsal.md); additive real API/native/DB rehearsal after original W14 restore, six pairs/full CSV oracle/frontend consumer and seven packaged road controls. Native REST road protocol passes locally; real PostGIS evidence is an exact-head CI gate. |

## Audit A — plan before code, 20 November 2026

Main `a903d20d7c25d34fb6e56ebe5cc21d30d94706ee`; open PR #59
`ebe45248244d8e2e6e62926330c27721b390127d`, #61
`afb17860e099cb24159608347fc55a3a3dc5bae9`. Ordinary merge-tree checks were clean
before W16 edits. All three №2 requirements and all six shared Final DoD are
covered with separate owners. Historical #58 UTF-8 and #59 archive findings are
fixed; remaining W15 integration is explicitly pending. See plan §12 for scope,
rehearsal write ordering, separate artifacts and portable canonical-byte hashes.

## Shared Final DoD and handoff

| Shared condition | №2 contribution and remaining acceptance |
|---|---|
| v1.0.0-rc1 / v1.0.0 | Exact routing identity and evidence supplied; participant 3 creates tag after accepted joint candidate and required reviews. No tag here. |
| Clean Docker startup | New CI checkout/image/API/DB proof; №3 real-source bootstrap #59 is integrated in main and retains its separate clean/repeat CI gate. No local Docker claim. |
| Green CI | All existing jobs/steps preserved. Exact-head runs/artifact links are recorded in the W16 PR linked to Issue #62 after execution; this pre-publication report does not claim DB skips as passes. |
| Demo snapshot | Pinned dev-mini/Houston/full EU inputs; model/native/batch/request identities in runtime artifact. Scientific real-ML scope remains separate. |
| Backup | Existing dump/empty-template0 restore verifies original four immutable pairs before W16 writes. DB freeze/backup ownership №1/№3. |
| Full rehearsal | Automatic routing/Scenario proof and live script; W15 UI is integrated. Joint second-person and assistive-technology acceptance remain pending. |

## Audit B — initial finished candidate, before #59 integration

Repeated 20 November 2026 after implementation and final measurements. Main and
the only open PRs #59/#61 were freshly fetched again (no closed refs/prune):
the same full SHAs as audit A, zero unresolved threads. Ordinary W16↔main,
W16↔#59, W16↔#61 and sequential main+#59+#61+W16 merges are clean. Temporary
merge commits use actual parents; peer commits were not copied into W16.

Runtime test tree `7198e77673fb020da13484d519832eb0c34dd46c` (temporary commit
`65f88935951428ba27ebc764a82656a06b09c44b`) preserves all original jobs/steps in
order, including #61's pinned Ubuntu 24.04 / Playwright 1.56.1 browser flow and
#59's separate real-source workflow. W16 has no changes to C++ implementation,
Backend/ML runtime, contracts/OpenAPI, ETL, DDL/migrations, Compose/image or locks.
Subsequent evidence/report edits are documents and three raw timing JSONs only;
their final merge trees are checked again before pushing.

| Executed check | Result |
|---|---|
| Fresh native build | GCC 16.1.0, Ninja, pybind11 3.1.0, CPython 3.12.14 x64, Release/NDEBUG; 61/61 unfiltered CTest, real module import |
| W16 branch full pytest | 415 passed, 113 skipped (disposable DB/artifact gates), 44 subtests; three existing HTTP-422 deprecation warnings |
| Joint tree full pytest | 420 passed, 113 skipped separately, 44 subtests; same native component inputs |
| Frontend | W16 build/typecheck/lint + 165/165; joint W15/W16 runtime build/typecheck/lint + 171/171, no skips |
| New freeze regressions | Canonical LF/CRLF, modifications/additions/deletions, staged-only drift, tampered inventory and pending-integration rejection |
| Native REST rehearsal protocol | Houston exact directed control and all six full EU coordinate controls pass; foreign graph is rejected. Local DB counters are explicit doubles, not PostGIS proof. |
| Candidate inventory | 86 canonical files; identical fingerprint in W16 and joint tree; strict pending-integration condition intentionally rejects the candidate |
| Final benchmark | New 900 calls; all raw hashes/native/inputs/build/clean revision and independent median/nearest-rank P95/expanded ratios/memory arithmetic verified |

Measurement component source `2d8d6d645e7e6c5f6fa4789ad89519d303e5d6fc`, source tree
`8729e95c987f3497dc9d7f38d15403f3d7a876ab`; clean measured code
`adbb5d2057f2d7811426a096c06395d3d9dc7215` includes the reviewed inventory.
Component SHA-256 `25db4b2d55602fc4763187c82cfa973a6cf4906f9b4fa19e6f0b35aebd207ff7`.
Native Windows SHA-256 `1abdf773b2c30227753f4d1bbf7a4c4e6c648a9cc7679c5749f5c8ea6a9c9355`.
Final timing/report publication is a later documents/evidence commit; it does not
replace the measured revision. No local Docker/PostGIS, manual screen-reader or
second-person acceptance is claimed.

Both methodical audits cover all three participant-2 items and all six shared
Final DoD rows above. Component work is reviewable; final router/release sign-off
still requires accepted W15 #61 integration, exact-head green CI and joint
rehearsal/reviews. Participant 3 owns tag/startup/Backend-ML freeze, participant 1
owns DB freeze. No tag, main merge, schema/model change or user-volume deletion
was performed. The W16 PR records the final published SHA and fresh CI artifacts;
a new CI checkout merge SHA is kept distinct from source/measured commit IDs.

## Integration update — 20 November 2026, after #59 merge

Accepted main `3719ae76f0c25089a953f6b848839e10fe28d495` is merged into both
participant-2 branches. #59 is closed/merged and is removed from active pending
integrations; only the current head of #61 remains in the refreshed inventory.
Closed PR refs were not fetched. Historical audit A/B identities above describe
the original measurements and are not rewritten as new performance evidence.

GOGSIM's #61 reproduction comment is fixed there: the linked Ninja build uses
`build/router`, shared by `PYTHONPATH` and every `--native-dir`; multi-config
Release is explicit. W16 now also provides its configure/build/CTest/import
sequence for `build/week16/native`, followed by one shared native-directory
variable for all three commands. A fresh local build in `build/router` passed
61 CTest cases. All three documented benchmark commands for each week passed
short runs (2 samples / 1 warmup, both workers, full EU counts and dev-mini);
these 120 timed calls are smoke evidence only. uv is unavailable locally, so
validation uses the managed Python with the existing dependency
environment and explicit Windows compiler settings, not a clean uv-install claim.

No router/input/benchmark-driver byte changed: the component fingerprint remains
`25db4b2d55602fc4763187c82cfa973a6cf4906f9b4fa19e6f0b35aebd207ff7`.
The original W15/W16 raw JSON and measured revisions stay unchanged. Current
inventory source/main/pending identities are in `router-freeze.json`; new
published-head CI/artifact evidence and final compatibility trees are recorded
in [PR #63](https://github.com/GOGSIM/freight-disruption-radar/pull/63).

## Integration audit — 22 November 2026, after #66

Accepted main `220b74799495bf693ca362659ddcd9bec274bcc2` includes #61, #63,
#64 and #66. Its parent `20a0ce6` contains the reviewed integration; the last
main delta updates README only. No other PR was open at the pre-push inventory check. The earlier
#66 conflicts in the routing and demo workflows were resolved before its merge;
both the W15/W16 routing checks and the DB/browser checks remain present.

Participant 2 reviewed the overlapping freeze exceptions in #66. Only
`compose.yml`, `pyproject.toml` and `uv.lock` differ from the original 86-file
router inventory. The TCP healthcheck distinguishes the final PostgreSQL server
from its initialization-only Unix socket. The explicit Numba requirement resolves
the Python 3.11 installation issue; a fresh `uv sync --frozen --all-extras`
installed SHAP 0.51.0, Numba 0.68.1 and llvmlite 0.50.0, and all three imported.
Native algorithms, bindings, graph/data inputs, REST contracts and benchmark
drivers have no changes in this integration.

The independently resolved audit tree `3adf1391fed443caf21e42c8caa64f31fb21a0c9`
passed **358 pytest tests, with 143 skips recorded separately and 44 subtests**
in the fresh locked Python 3.11 environment. Skips include unavailable native
and disposable PostGIS gates. Its runtime bytes match final main; the subsequent
delta consists of inventory/documentation updates and disposable API-container
cleanup in CI. Two independent training processes reproduced all 15 probabilities,
the 9/3/3 split, pinned CRLF dataset SHA
`74f67a8f85faa5e0b3642e709b7be7db747bf64419ff1e93e23ccb48713aab72`
and model `logistic_regression-risk-features-v1-8a589c370f0b`.

This follow-up captures the current main/source identity and removes the settled
#66 dependency after that review. The component still contains 86 canonical files,
with fingerprint `a7e288e4e630860c3de19b4c21e8719db9f14ddef97a00c43e2372281178823c`.
Backend/ML inventory has 164 files and no pending dependencies. Both inventories
must pass their read-only `--require-integrated` checks. The capture/check policy
and all frozen source bytes are retained; this follow-up changes metadata and
documentation only.

The original W15/W16 benchmark measurements and their environment/native hashes
remain historical evidence on their original revisions. No new performance
result is inferred from the dependency fix. Exact-head CI, live PostGIS/Docker
checks, protected backup and joint/manual acceptance remain release gates;
passing component integrity does not publish or authorize a tag.

The follow-up also passed **59 native REST/Scenario/rehearsal/freeze pytest tests**
with the existing CPython 3.12 native module, and **61/61 CTest cases** with the
existing Release build. These runs are separate from the locked Python 3.11 suite;
the C++ sources match current main, and no fresh build or timing claim is made.
Both strict component checks pass: router 86 files, Backend/ML 164 files, pending
lists empty. The new PR records its exact commit and CI outcome after publication.
The accepted README states that GitHub Actions are disabled. No successful
exact-head CI run is claimed for this follow-up; publication as a draft preserves
that outstanding validation condition.
