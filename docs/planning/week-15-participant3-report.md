# W15 participant 3 — demo bootstrap handoff

Branch: `codex/week15-participant3-demo`, based on W14 implementation head
`8357d21`. W14 PR #55 is merged remotely, but this checkout could not fetch
the updated `main` through its SSH remote. Rebase this branch onto current
`main` before review; do not treat local `main` as the latest base.

## Deliverables

- `scripts.bootstrap_demo` starts an isolated `freight-w15-demo` Compose
  project, loads the pinned EU sources, checks dev-mini ML/route/scenario and
  EU analytics/route/unavailable-risk responses, then writes an ignored report.
- `scripts.week15_sources` builds and verifies a stable ZIP with the three
  original source files. The proposed GitHub release asset is
  `w15-demo-snapshot-v1/w15-eu-sources.zip`, size **2,051,487 bytes**, SHA-256
  `6b8da34385e84571c8edf83710b407e918ec47b6629cd2795cf6dffcf713a9b4`.
  All three member hashes match their source manifests. The ZIP uses stored
  entries and fixed metadata so source bytes and output are repeatable.
- OpenAPI guide, dev-mini model card and EU ETL guide link from README. The
  model card reports a local reproduction of the synthetic baseline, not a
  Houston or EU scientific result.
- `.github/workflows/week15-demo.yml` provides a fresh GitHub runner rehearsal
  and uploads `w15-rehearsal.json` when run manually after asset publication.

## Verification and remaining gates

On 17 November 2026, `ruff check` passed for new Python files. The source
archive was packaged twice and revalidated against the checked-in SHA-256.
Targeted pytest selection: **8 passed, 2 skipped**; the skips require the
native router module unavailable in this local Python environment. OpenAPI
snapshot test passed. Python compilation, workflow YAML parsing and
`git diff --check` passed.

The GitHub release asset is **not published** yet: this environment has no
authenticated GitHub browser session, GitHub release upload tool or CLI
credential. The exact ZIP is available locally at
`data/processed/w15-eu-sources.zip` and must be uploaded unchanged to the
URL recorded in `demo-archive.json`. The local Docker CLI is installed, but
its daemon is unavailable, so the full Compose/HTTP clean-clone rehearsal
and rerun are not claimed. After upload and Docker availability, run the
command below from a fresh checkout (or trigger the manual workflow), inspect
the report and repeat the command to confirm release idempotency:

```text
uv run python -m scripts.bootstrap_demo
uv run python -m scripts.bootstrap_demo --skip-build
```

Acceptance requires both runs to succeed, the EU 44,000-tonne total and
three GDACS events, unchanged release IDs and no added source rows on repeat.
The current Eurostat API still returned the pinned bytes on 17 November, but
GDACS returned a different response; fetching that endpoint is therefore not
a substitute for the archived original. Local source-only validation accepted
two Eurostat records, three selected GDACS events and both GISCO country zones.
Participant 1 should review the EU source meanings and mappings; participant 2
should review the route and scenario result. No new REST schema or DB migration
is introduced by W15.
