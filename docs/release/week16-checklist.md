# v1.0.0-rc1 release checklist

Release owner: participant 3. Fill evidence on the actual final main commit.
Unchecked items block publication; a component integrity check alone cannot release.

## Integration and reviews

- [ ] Participant 1 [#64](https://github.com/GOGSIM/freight-disruption-radar/pull/64)
  accepted: DB freeze, final SQL/PostGIS queries and demo analytics.
- [x] W15 #59 and #61 accepted in base main `3cafb9ea021b23abe7151f97e00616728fcd698e`.
- [ ] Participant 2 #63 accepted; router inventory updated after #61 integration.
- [ ] Participant 3 freeze changes reviewed and merged via PR.
- [ ] Fresh PR/main identities recorded; Backend/ML and router inventories agree
  with the candidate and both pass `--require-integrated`.

## Candidate validation

- [ ] Record final main commit and all CI run/checkout SHAs. Required jobs green;
  enumerate skips and ensure native/PostGIS E2E actually executed in their jobs.
- [ ] `week16-backend` passes locked-environment model reproduction and OpenAPI.
- [ ] Participant 2 reviews the W16 Numba/llvmlite lock startup fix and reconciles
  router inventory. Full locked installation passes locally on Windows Python 3.11;
  verify it in CI too. Preserve historical benchmark environment identities.
- [ ] PostgreSQL init-only server regression passes with the TCP Compose probe;
  participant 2 reviews this overlapping Compose freeze exception.
- [ ] Fresh Docker startup and repeat import pass on the candidate; preserve both JSONs.
- [ ] Restore the backup into an empty template0 target with existing W14 checks.
  Preserve original checkpoint before W16 calculations; record dump SHA-256,
  checkpoint SHA-256, protected storage location and successful restore evidence.
- [ ] #63 W16 additional routing/consumer checks pass with their separate artifact.
- [ ] Second person follows README without undocumented steps. Record participant,
  date, commit, results and remaining issues. Record manual keyboard/screen-reader
  acceptance separately from automated browser checks.

## Isolated local startup

Use a fresh project name that has no existing volumes and free ports. The bootstrap
now accepts `--project` and `--report`; their defaults preserve W15 usage.
Set API/FRONTEND/POSTGRES_PORT in the process environment before the commands below
if default ports are occupied. Frontend is rebuilt with the chosen API port.
Do not reuse or delete a user's existing project or volumes.

```text
uv run --frozen python -m scripts.bootstrap_demo --project freight-w16-p3-rehearsal --report data/processed/w16-first.json
uv run --frozen python -m scripts.bootstrap_demo --project freight-w16-p3-rehearsal --skip-build --report data/processed/w16-repeat.json
```

An original local ZIP can be supplied via `--archive PATH`; private initial
download needs a read token. Do not replace pinned originals with current upstream
responses. The repeat may publish new test scenarios but must preserve EU source
release IDs and source row counts. Both saved-result reads must equal the response
from the calculation. Existing W15 CI performs clean/repeat runs on an ephemeral
runner and saves container status/logs on failure **before** cleanup.

## Publish only after every gate above

1. Confirm the selected commit is the tested remote main, and `v1.0.0-rc1` does
   not already exist locally or remotely. Do not move or overwrite an existing tag.
2. Complete [release notes](v1.0.0-rc1.md), linking CI, reports, snapshot and protected
   backup evidence. Hash artifacts before uploading; exclude secrets and raw models.
3. Create annotated `v1.0.0-rc1` on that exact commit and push only that tag.
4. Create a GitHub **prerelease**, attach non-sensitive reports/checksums and link
   the existing pinned demo source asset. Keep DB dumps in protected storage.
5. Verify remote tag target, prerelease state and downloaded asset checksums.

Stable `v1.0.0` is a separate release decision. A skipped or failed gate leaves
the candidate unpublished; record the reason in the participant 3 report.
