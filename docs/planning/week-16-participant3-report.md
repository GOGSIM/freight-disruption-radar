# W16 participant 3 — Backend/ML freeze and RC preparation

Issue: [#65](https://github.com/GOGSIM/freight-disruption-radar/issues/65).
Branch: `codex/week16-participant3-release`, based on accepted main
`3cafb9ea021b23abe7151f97e00616728fcd698e` (#61).

## Delivered

- Canonical Git Backend/ETL/ML inventory and read-only checker with staged,
  untracked, deleted and working-tree drift rejection.
- Independent-process synthetic model reproduction with pinned dataset/model,
  leakage audit, split and probability checks; candidate/environment evidence.
- Dedicated locked-environment CI for freeze, OpenAPI and model reproduction.
- W15 CI failure diagnostics preserved before cleanup.
- Bootstrap options for isolated projects/separate reports, stale-success removal,
  and immutable saved-result reread checks.
- [Freeze policy](../release/backend-freeze.md), [release checklist](../release/week16-checklist.md)
  and [RC release notes draft](../release/v1.0.0-rc1.md).

## Validation

On 22 November 2026:

- Ruff for changed Python, YAML parsing and `git diff --check` passed.
- Full unit suite: **339 passed, 142 skipped, 44 subtests passed**. Personal
  `DATABASE_URL` and in-memory dotenv values were cleared in the test process;
  the user's `.env` was not changed. The first unrestricted run encountered
  unavailable DB configuration; it is not claimed as a passing run.
- Targeted freeze/OpenAPI tests initially passed 19/19; the later LF/CRLF identity
  regression passed. Full-suite Git fixtures now explicitly isolate host-injected
  Git config after older tests clear/restore process environment on Windows.
- Docker PostGIS/native/ML E2E: **9 passed, 1 skipped** on the disposable source.
  Skips are not counted as acceptance of their optional coverage.
- Original source ZIP repackaged: **2,051,487 bytes**, exact published SHA-256
  `6b8da34385e84571c8edf83710b407e918ec47b6629cd2795cf6dffcf713a9b4`.
- Two separate training processes reproduced all 15 probabilities on Windows
  and separately on Linux. The existing writer uses CRLF vs LF; both raw-byte
  dataset/model identities are pinned and canonical LF content must match.
- Initial fresh Compose startup and repeat both passed on isolated project
  `freight-w16-p3-20261122`, ports 18016/18017/15416. These development runs used
  a dirty checkout and are **not final-candidate evidence**. Repeat retained EU
  releases 4/5/6, 44,000 tonnes, 2 zones, 3 hazards and 1,365 route edges; risk
  stayed HTTP 503. Eurostat skipped 2 records and GDACS skipped 3 on repeat.
- W14 four-pair routing checkpoint captured before dump. Restore into a separate,
  initially empty template0 database `freight-w16-p3-restore-20261122` passed;
  immutable reads caused no new inference. Checkpoint SHA-256
  `4c242e7493f15aca8466db7703959d047465650b3cd7f585eea3d74efa0f786e`;
  dump SHA-256 `d628d91e86c109a5649cba314d15e3b4c8850dddbfabd0bd20f1df812c9348ef`.
  Local dump is ignored `backups/w16-p3/routing.dump`; managed off-machine
  protected retention remains a release gate. Later E2E writes are not compared
  to the earlier backup's counts.

The committed component source is `a46cb0c1ffeff5d066afd091c5028fbbddbec844`;
inventory commit `2bb18841d862ef1906bddb17feb5a3e347187595` records **162 files**,
fingerprint `9c4d2fd5638ada614968c8b5c4328405ef6b5d7c84cfe1559903dc9009947ad8`.
Subsequent fixture/report changes do not change frozen runtime bytes.
Reports, originals, model artifacts, build output and dumps stay outside Git.

## CI blocker

[PR #66](https://github.com/GOGSIM/freight-disruption-radar/pull/66) is draft.
At head `2bb18841d862ef1906bddb17feb5a3e347187595`, all 14 Actions jobs ended
before any steps started. The [new workflow run](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/45034006393)
annotation explicitly reports failed recent account payments or a spending limit
that needs increasing. Job logs do not exist. This is an account-side blocker;
none of these runs constitute code validation. Resolve GitHub Billing & plans
and rerun all required workflows on the final candidate. No spending settings
were changed and no repeated reruns were requested.

## Outstanding shared gates

At initial implementation, #63 is draft at
`874140e002b08a292cef9d7213a18105b0489cdb`. #61 is already merged; #63 still
declares it pending in its inventory. Participant 2 must reconcile that inventory
with accepted main before final sign-off. No routing/native/benchmark input or
contract change is included in this participant 3 work.

Participant 1 DB sign-off, #63 acceptance, exact-final-main CI, protected backup,
restore and second-person/manual acceptance remain explicit release gates.
No release tag or prerelease may be claimed until those conditions are evidenced.
