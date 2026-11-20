# W16 participant 2 — router component candidate

Implementation branch: `konash/week-16-participant-2-router-freeze`.
Issue [#62](https://github.com/GOGSIM/freight-disruption-radar/issues/62).
Source requirements: [README W16](../../README.md), participant 2 and Final DoD;
[detailed plan and audit A](week-16-participant-2-plan.md#12-аудит-a-перед-реализацией--20-ноября-2026).

| Participant 2 requirement | Deliverable / acceptance |
|---|---|
| Router freeze | [Inventory and policy](../routing/router-freeze.md), read-only integrity check and drift regressions. Component candidate; W15 #59/#61 integration/review remains pending. |
| Final benchmark | [Fresh W16 raw-backed report](../benchmarks/week-16-router.md); clean measured commit, full EU + dev-mini, 30/3, both EU orders, independent recalc. Results filled after execution. |
| Shortest/safe/scenario demonstration | [Protocol](../routing/release-rehearsal.md); additive real API/native/DB rehearsal after original W14 restore, six pairs/full CSV oracle/frontend consumer and seven packaged road controls. CI evidence filled after exact-head run. |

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
| Clean Docker startup | New CI checkout/image/API/DB proof; №3 real-source clean bootstrap #59 stays a separate dependency. No local Docker claim. |
| Green CI | All existing jobs/steps preserved; exact-head status recorded after execution. Pending integrations do not bypass integrity or tests. |
| Demo snapshot | Pinned dev-mini/Houston/full EU inputs; model/native/batch/request identities in runtime artifact. Scientific real-ML scope remains separate. |
| Backup | Existing dump/empty-template0 restore verifies original four immutable pairs before W16 writes. DB freeze/backup ownership №1/№3. |
| Full rehearsal | Automatic routing/Scenario proof and live script; W15 UI integration, joint second-person and assistive-technology acceptance remain pending. |

## Audit B — finished candidate

To be filled from actual tests, raw measurements, fresh main/open-PR merge trees
and exact published-head workflow/artifact verification. This section must not
turn pending shared conditions into release approval.
