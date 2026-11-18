# W15 participant 3 — demo bootstrap handoff

Development started from W14 implementation head `8357d21` in the local
`codex/week15-participant3-demo` checkout. PR #59 was published as a
W15 change on remote `main` `124cc744`, which already includes W14.
The local SSH remote cannot be fetched in this environment, so the local and
remote commit SHAs differ; use the PR head for integrated CI evidence.

## Deliverables

- `scripts.bootstrap_demo` starts an isolated `freight-w15-demo` Compose
  project, loads the pinned EU sources, checks dev-mini ML/route/scenario and
  EU analytics/route/unavailable-risk responses, then writes an ignored report.
- `scripts.week15_sources` builds and verifies a stable ZIP with the three
  original source files. The published GitHub pre-release asset is
  `w15-demo-snapshot-v1/w15-eu-sources.zip`, size **2,051,487 bytes**, SHA-256
  `6b8da34385e84571c8edf83710b407e918ec47b6629cd2795cf6dffcf713a9b4`.
  All three member hashes match their source manifests. The ZIP uses stored
  entries and fixed metadata so source bytes and output are repeatable.
- OpenAPI guide, dev-mini model card and EU ETL guide link from README. The
  model card reports a local reproduction of the synthetic baseline, not a
  Houston or EU scientific result.
- `.github/workflows/week15-demo.yml` runs on the PR or manually, performs
  first and repeated clean-runner rehearsals, and uploads both JSON reports.

## Verification and review

On 17 November 2026, `ruff check` passed for new Python files. The source
archive was packaged twice and revalidated against the checked-in SHA-256.
Targeted pytest selection: **8 passed, 2 skipped**; the skips require the
native router module unavailable in this local Python environment. OpenAPI
snapshot test passed. Python compilation, workflow YAML parsing and
`git diff --check` passed.

The exact ZIP was published on 18 November 2026 as
`w15-demo-snapshot-v1/w15-eu-sources.zip`, using the SHA-256 and size recorded
in `demo-archive.json`. The release target is the W15 PR branch. The first
[clean GitHub runner rehearsal](https://github.com/GOGSIM/freight-disruption-radar/actions/runs/44324134014)
passed and uploaded both JSON reports. Its first run loaded two Eurostat rows
and three GDACS events. The second preserved release ID 4 and skipped both
Eurostat rows and all three GDACS events.

After Docker was enabled, the first local Compose run found an existing
bootstrap bug: dev-mini inserts explicit release IDs 2 and 3 while the
`meta.dataset_releases_id_seq` sequence remained at 1. W15 fixes the bootstrap
to synchronize it. A full run on the same database then passed, followed by a
second run with `--skip-build`. The repeat preserved EU release IDs 4, 5 and 6;
Eurostat skipped both existing records and GDACS skipped all three. The ignored
`data/processed/w15-rehearsal.json` has `status: ok`, dev-mini prediction,
route and scenario results, EU 44,000 tonnes, 2 zones, 3 hazards, a 1,365-edge
EU route and HTTP 503 for unavailable EU risk inference.

The local runs explicitly supplied the verified archive. To reproduce the
clean-clone check locally, set `GITHUB_TOKEN` with Contents read access to this
private repository, then run the commands below from a fresh checkout. The PR
workflow performs the same two runs and saves both reports:

```text
uv run python -m scripts.bootstrap_demo
uv run python -m scripts.bootstrap_demo --skip-build
```

Both runs succeeded. The bootstrap checked the EU 44,000-tonne total, three
GDACS events, unchanged release IDs and no added source rows on repeat.
The current Eurostat API still returned the pinned bytes on 17 November, but
GDACS returned a different response; fetching that endpoint is therefore not
a substitute for the archived original. Local source-only validation accepted
two Eurostat records, three selected GDACS events and both GISCO country zones.
Participant 1 should review the EU source meanings and mappings; participant 2
should review the route and scenario result. No new REST schema or DB migration
is introduced by W15.
