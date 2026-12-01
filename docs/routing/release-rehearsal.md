# W16 shortest / safest / scenario demonstration

Use the real API/native/PostGIS stack from [README](../../README.md#быстрый-запуск).
Preview fixtures demonstrate layout only. W15 Scenario UX/browser acceptance
depends on [#61](https://github.com/GOGSIM/freight-disruption-radar/pull/61).
The real-source clean bootstrap from [#59](https://github.com/GOGSIM/freight-disruption-radar/pull/59)
is integrated in main `3719ae7`. Accept #61 and complete the joint rehearsal/reviews
before final routing sign-off.

## W17 endpoint policy setup

W17 requires explicit coordinate policy on the **API process**. Before starting
the disposable source/restore API, load
`backend/tests/fixtures/w16-endpoint-policies.test.json` into
`ROUTING_ENDPOINT_POLICIES_JSON`. Setting it only on the verifier client does not
configure an already running API. For example, in PowerShell:

```powershell
$env:ROUTING_ENDPOINT_POLICIES_JSON = Get-Content backend/tests/fixtures/w16-endpoint-policies.test.json -Raw
```

Then start the isolated Compose services described below. The CI job selects the
same fixture explicitly for its disposable source and restored target. The EU
entry is copied unchanged from participant 1's test proposal at PR #69 head
`dfd55327641237c1a0c8b3277b1210fb09f588da`: graph/network identity, inclusive bbox,
1000 m threshold and `w17-p1-test-bbox-v1`. It is not production activation;
application/Compose defaults remain `[]`. No Houston policy is needed for its
existing node-ID control.

The W16 driver checks the live EU graph/network and selected policy before any
scenario/prediction publication, and records the observed policy in its report.
It passes that initial context to the road controls and sends its graph, network
and endpoint policy versions as conditional headers on every EU coordinate
request. A changed version fails the request; context comparisons before and
after controls also reject a changed snap limit or coverage bbox under the same
version. The report includes a separate copy of the observed bbox. Such a
run stops without writing a successful report for the changed policy.
The seven original physical-distance controls and immutable-read assertions are
unchanged. Historical W16 inventories are not refreshed. Active CI checks the
separate [W17 candidate sets](../release/week17-freeze.md), then exports the
matching router record for this driver. Pending integration and joint acceptance
remain separate from source integrity.

## Live sequence

1. Use a clean clone of the agreed candidate, copy `.env.example` to `.env`,
   select free API/frontend/Postgres ports there, then start the README Compose
   services. Confirm `/health/ready`, ready data packs and graph versions. If ports
   change, rebuild frontend so API URL and write Origins match the same stack.
2. Open `map.html`, select dev-mini and nodes 1 → 6. At default lambda 2 the pinned
   synthetic context yields physical shortest `101,103,105` (3000 m), safest
   `107,109,111` (3600 m). Show distance, weighted/max risk and ordered segments.
   Keep hazard/impact/lambda nested in `risk_context`; omission of risk context is
   a base-only request with safest unavailable.
3. Publish block `103`: scenario shortest becomes `107,109,111`; baseline remains
   unchanged. Reset, set manual risk `0` on `103`: physical trace must say zero
   and `source=scenario`. Risks of adjacent edges can still make a detour safer.
4. Set manual zero on `101,103,105`: shortest chain also becomes safest. Block
   `101,107`: scenario unreachable, baseline still visible, no scenario shape.
   Lambda `0` preserves zero and the physical objective. Reverse 6 → 1 uses
   `106,104,102`; 1 → 1 has empty edges, zero metrics and `geometry: null`.
5. Record scenario/result/calculation UUID, graph/network/model version, batch
   fingerprint, request and overrides. Read saved result GET twice: same UUID and
   payload without new inference. Reload workspace URL: new calculation/result
   with the saved scenario; do not call this immutable-result reading.
6. Show explicit 404/409/422/503 errors, clear stale traces after context/errors,
   keyboard navigation, immediate EdgeId control update and reset focus, live
   status and horizontally scrollable table at 320/768/1280 widths. W15 browser
   harness covers the automatic portion; a second person/screen reader is a
   separate recorded acceptance, not claimed by automated checks.
7. Show Houston 1082.754 m pinned road control and EU six coordinate directions
   from [control-routes](../../data/packs/eu-nl-de-be-2024/routing/control-routes.json).
   EU uses all arrival states; one directed transition block is not a universal
   physical road closure. EU ML is unavailable, no US hazards/ML overlays.

`dev-mini` is synthetic; predictions are scores, not observed delays, financial
losses or a safety guarantee. Model coverage can be partial: fallback edges retain
base risk. Routing lineage/explanation availability must be shown honestly.
Matching prediction explanation GET is checked separately; it does not turn
incomplete routing lineage into complete provenance. Houston scientific ML and
EU ML acceptance remain outside this demonstration.

## Automated candidate evidence and restore

The existing `week14-routing` workflow starts a disposable source, captures four
real ML-aware pairs, dumps DB and restores only into an empty `template0` target.
The original verification and four-record UI consumer remain unchanged. This
proves the old persisted pairs survived restore without inference/new publications.

Only **after** those checks, the W16 supplemental step uses that restored target
to calculate six new pairs: the four W14 controls plus block-103/manual-zero-103.
It rereads them, checks native/graph/model identities, full immutable CSV geometry
for road/segments/full routes, explanations, unchanged publication counts during
reads, and the production frontend validator. Seven additional base HTTP controls
exercise Houston and all six full EU directions without ML publication.

Artifacts are separate: `week14-routing-evidence` retains its original four-pair
checkpoint; `week16-routing-evidence` contains the new six-pair wrapper, road
controls, candidate checkout SHA, freeze SHA and component fingerprint. The new
calculations deliberately add publications, so old backup counts are never
compared after these writes. Restart alone does not substitute for dump/restore.

The W16 script publishes test scenarios and requires an initialized model and
writable DB. Run it only on a disposable rehearsal target after the original W14
verification; do not run negative fixtures or remove user volumes. Recheck the
downloaded artifact with `node frontend/scripts/verify-week16-checkpoint.mjs FILE`.
Actual run/artifact links and remaining shared gates are in the
[report](../planning/week-16-participant-2-report.md). No backup/model/raw source
or native build output is committed.
