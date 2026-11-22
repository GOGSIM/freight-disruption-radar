# W16 participant 3 — Backend/ML freeze and RC preparation

Issue: [#65](https://github.com/GOGSIM/freight-disruption-radar/issues/65).
Branch: `codex/week16-participant3-release`, based on accepted main
`3cafb9ea021b23abe7151f97e00616728fcd698e` (#61).

## Delivered

### Current integration and CI status (2026-11-22)

Main `75ccb6c2557b0f7cd1c84f78ff4a280d3a38ffbc` includes #63 and #64 and is
merged into this candidate. Workflow conflicts retain the Ubuntu 24.04 fallback
and all inherited verification/diagnostic steps. The native API Docker job now
removes a stale `freight-api-native` before starting and always removes its
container after diagnostics, including when the packaged EU check fails.

Both component inventories are reconciled with this integration. Backend/ML
runtime bytes are unchanged; its inventory adds the inherited ETL freeze test
(164 files total). Router differences are limited to the previously
documented Python dependency and TCP readiness fixes. Router-owner review of
those differences remains required through pending #66. Historical benchmark
measurements below retain their original revisions.

At the owner's request, repository Actions are disabled and the temporary local
runners, registration, credentials and rehearsal infrastructure were removed.
No self-hosted runner or live demo is currently maintained on the owner's PC.
The CI/billing and local-demo descriptions below are historical evidence, not
current service availability or a claim of a green final CI run. No release tag
or prerelease has been published.

Review-fix validation: 39 targeted Backend/ML/router/ETL/OpenAPI tests passed.
All six workflow YAML files parse; both cleanup scripts pass Bash syntax and
four mocked existing/missing-container scenarios. No containers or runners were
started for these checks. Both recaptured component integrity checks pass; the
router inventory deliberately retains pending #66 for owner review/integration.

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
  The skipped precision-write case was then run separately with
  `WEEK8_DISPOSABLE_TEST_DB=1`: **1 passed**. All ten selected cases executed.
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

The initial committed component source is `a46cb0c1ffeff5d066afd091c5028fbbddbec844`;
inventory commit `2bb18841d862ef1906bddb17feb5a3e347187595` recorded **162 files**,
fingerprint `9c4d2fd5638ada614968c8b5c4328405ef6b5d7c84cfe1559903dc9009947ad8`.
The dependency startup exception below supersedes that initial inventory;
the active `docs/release/backend-freeze.json` records its final source and fingerprint.
The dependency-only inventory was followed by the verified Compose startup fix.
Active source: `f6bbc6cb8e5d5fb55c79c8da560dadf289d98eaa`, **163 files**,
fingerprint `c2aed91ad75f87f887dd5bea8a9af689ff4427b4ea5eeb6b3ce9eca64ff55419`.
Reports, originals, model artifacts, build output and dumps stay outside Git.

## Clean-clone and dependency acceptance

Clean clone `e41af720666291edf2f2b7ac32c3a2bd478c30a6` started on new volumes
without a personal `.env`, project `freight-w16-p3-clean-20261122`, ports
18020/18021/15420. Both first and repeat reports have `status: ok`, the exact
commit and `tracked_or_untracked_changes: false`. Repeat retained all EU values
and used verified local inputs. SHA-256:

- `data/processed/w16-clean-first.json`:
  `17367f91c823aa3fc08bdb660a194221ee5618878d9ff52250e10971dacfe38a`.
- `data/processed/w16-clean-repeat.json`:
  `b8aada0883589821d28046cf04968a7ef4d6b15546d9daa6d073785d7b970798`.

These bootstrap commands reused the host Python environment for the orchestration
script and the Docker build cache; they are not a new-machine uv installation proof.

A separate full `uv sync --frozen --all-extras` on Python 3.11.7 reproduced an
existing lock defect: llvmlite 0.36.0 supports Python <3.10 and refused installation.
W16 adds `numba>=0.61` to ML requirements and refreshes only the affected resolution:
Numba 0.68.1 / llvmlite 0.50.0, removal of their old setuptools requirement and
a SHAP fallback for Intel macOS. NumPy and scikit-learn resolutions are unchanged.
Full installation, including SHAP, succeeded in the isolated clone after this fix.
The complete unit suite in that fresh locked environment also passed:
**339 passed, 142 skipped, 44 subtests passed**. This is separate from the earlier
managed-environment run and from Docker DB/native E2E.
The new workflow retains full all-extras installation; no packages are excluded.
This reproduced startup fix is a proposed freeze exception, pending participant 2
review of overlapping pyproject/lock bytes and recapture of router inventory.
Historical measured revisions/timings are not rewritten.

Read-only merge-tree check against #63 `874140e` produced conflict-free tree
`07eaced6f0fe5b0467e6f1e9f3b5d6fc18b1d5cd` **before** the dependency exception;
no Backend/ETL/ML/contract/Compose delta came from #63. The new lock change needs
a fresh integration check and component reconciliation, not automatic sign-off.
After dependency fix commit `c63897f`, merge-tree against the same #63 head is
also conflict-free, tree `cafe27b63ef6a9a987cbf11938f033a86885f785`.
Component reconciliation/review is still required despite textual merge success.

## Reproduced clean-start race and fix

The next clean clone (`c93854d`) with full locked dependencies reproduced
bootstrap exit 1. Logs are preserved in ignored
`data/processed/w16-startup-failure/compose.log`. At 15:01:22 UTC Alembic's
TCP connection was refused; the initialization-only Unix socket server was still
shutting down. The final PostgreSQL TCP listener became ready at 15:01:23 UTC.
The old default-socket `pg_isready` had incorrectly released Compose's health gate.
This establishes the local failure's cause; it does not establish the cause of
the historical #63 CI attempt whose container logs were not preserved.

The Compose DB healthcheck now explicitly uses TCP `-h 127.0.0.1`.
`scripts.verify_postgres_startup` uses the production Compose probe against a real
PostGIS container with delayed initialization. It confirms the temporary Unix
server is ready while the TCP health gate rejects it, then waits for final health.
The old probe was run as a counterexample and correctly rejected; the corrected
probe passed. Its CI job saves JSON or failure logs before removing only its
randomly named test container. This Compose change is another explicit freeze
exception requiring participant 2 review and router inventory reconciliation.

## Final local candidate evidence

Clean checkout `f0d49e70a369dc224ded4a1f8831fe713e04aefa` installed all 51 locked
packages into a fresh venv and completed first and repeat Docker startup on new
project `freight-w16-p3-tcp-20261122`, ports 18024/18025/15424. Both JSONs and
the delayed-initialization regression report have `status: ok`, the same commit
and `tracked_or_untracked_changes: false`. All EU values/release IDs remained
unchanged on repeat. The final 163-file integrity check and 20 targeted tests passed.

- `data/processed/w16-tcp-first.json` SHA-256:
  `7bae4cc396c274f23ba741bb25ca5f1e8b0d4a448cf9bbdda690a7fcacf2ebb0`.
- `data/processed/w16-tcp-repeat.json` SHA-256:
  `db384fcce65320f8dc7c1c139a700253277775cd1480f54f4a666fae37882f69`.
- `data/processed/w16-tcp-final-regression.json` SHA-256:
  `4a4df5b5e38a5c7065c304a30619b2e4422bd6576d168317496fa1499fc201fc`.

These runs used the verified original ZIP and available Docker layer cache;
the Python venv and database volumes were new. Earlier rehearsal projects were
stopped with volumes preserved. The final demo remains at `http://localhost:18025`.
Later workflow-order and dependency-metadata changes do not alter frozen runtime;
joint final-main CI and all reviews remain required before tag.

## CI blocker

The billing diagnosis below is historical. The owner subsequently selected
self-hosted compute. Dedicated repository-only Linux and Windows runners were
registered on the owner's PC; `CI_LINUX_RUNNER` / `CI_WINDOWS_RUNNER` now select
them through workflow expressions with the original hosted OS as fallback.
All 41 jobs across #63/#64/#66 retain their original steps; only runner selection
changes. Linux has an isolated Docker-in-Docker engine, separate work/temp/tool
volumes and no host Docker socket or personal directory mounts. Windows uses
an ignored dedicated runner work directory. GitHub spending settings remain $0.
See `ops/self-hosted/README.md` for operation and recovery. Live check results
are on PR #66; registration alone is not a passing CI claim.

[PR #66](https://github.com/GOGSIM/freight-disruption-radar/pull/66) is draft.
At head `2bb18841d862ef1906bddb17feb5a3e347187595`, all 14 Actions jobs ended
before any steps started. The [new workflow run](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/45034006393)
annotation explicitly reports failed recent account payments or a spending limit
that needs increasing. Job logs do not exist. This is an account-side blocker;
none of these runs constitute code validation. Resolve GitHub Billing & plans
or use the configured self-hosted runners, and rerun all required workflows on
the final candidate. No spending settings
were changed and no repeated reruns were requested.

## Outstanding shared gates

Participant 1's W16 DB freeze was found in open [#64](https://github.com/GOGSIM/freight-disruption-radar/pull/64),
head `c248e5e4ecc59a1d2ef281604039ebe0f8ff8be6`. Both #63 and #64 are recorded
as pending integrations. Its SQL/browser CI additions stay with participant 1;
this branch places failure diagnostics after the original report upload to
avoid the overlapping workflow insertion conflict, while retaining pre-cleanup logs.

At initial implementation, #63 is draft at
`874140e002b08a292cef9d7213a18105b0489cdb`. #61 is already merged; #63 still
declares it pending in its inventory. Participant 2 must reconcile that inventory
with accepted main before final sign-off. No routing/native/benchmark input or
contract change is included in this participant 3 work.

Participant 1 DB sign-off, #63 acceptance, exact-final-main CI, protected backup,
restore and second-person/manual acceptance remain explicit release gates.
No release tag or prerelease may be claimed until those conditions are evidenced.
