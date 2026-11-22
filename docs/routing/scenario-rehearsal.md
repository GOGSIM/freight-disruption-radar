# Scenario Workspace: startup and rehearsal

## Supported modes

| Mode | Provides | Does not establish |
|---|---|---|
| README Compose | PostGIS, migrations/bootstrap, actual native API, synthetic ML, static frontend | Real Houston ML acceptance or automatically loaded EU analytics |
| Developer native/API | Local compiled router and separately configured API/PostGIS | A compiler install, DB service or model artifact just by importing Python |
| Static preview | Layout and selected fixture screens | Persisted scenario API, inference, DB readiness or W15 clean-start DoD |

Use the main [README](../../README.md) as the startup source of truth. The W15
participant-3 bootstrap/archive remains subject to its own publication and
clean-runner gate; do not copy another participant's bootstrap into this script.

## Clean folder with Compose

Clone the exact published PR/release commit into a new folder. Do not copy build,
venv, node_modules, .env, model artifacts or old volumes. Install Docker/Compose
according to its normal platform instructions; check it is available before
executing subsequent steps. On a machine with occupied default ports, choose a
fresh Compose project and free ports consistently, for example in PowerShell:

```powershell
$ErrorActionPreference = 'Stop'
docker compose version
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose is required for this mode' }
$env:COMPOSE_PROJECT_NAME = 'freight-w15-p2-rehearsal'
$env:API_PORT = '18000'
$env:FRONTEND_PORT = '18080'
$env:POSTGRES_PORT = '15432'
docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw 'Compose startup failed; inspect this project logs' }
```

First check those ports are free. The Compose file propagates API/frontend ports
to the frontend build and allowed write origins. Open
`http://localhost:18080/scenario-workspace.html`, readiness
`http://localhost:18000/health/ready` and API docs on port 18000. Readiness must
report `ok=true` and PostgreSQL feature source; the UI must make real `/api/v1`
requests. Do not send checks to another process on a default port.

Record exact commit, OS/tool versions, command outcomes, graph/model/batch IDs,
scenario/result UUIDs and evidence URLs. Stop after a failing command. Logs must
not include private connection strings. Stop only your Compose project when done;
do not delete user volumes. Repeat startup/restart on the same dedicated volume
and read the previously saved result; that is persistence/idempotency, not an
empty-environment restore. W14 independently exercises dump/template0 restore.

## Routing and Scenario checks

Default `dev-mini`, nodes 1 → 6, verified context:
hazard `dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD`, impact `intersects-v1`, lambda 2.
The server resolves the trusted synthetic model. Do not supply client features.

| Action | Expected observation |
|---|---|
| Load baseline | Shortest 101,103,105; ML-aware safest 107,109,111; context and units visible |
| Reverse 6 → 1 | Own directed edges 106,104,102; not reversed positive-direction IDs |
| Block 103, save and calculate | Scenario detours; independent baseline still present; scenario/result UUIDs shown |
| Reset, manual risk 0 on 103 | Zero is retained in native diagnostic trace; blank input instead inherits |
| Block both exits 101 and 107 | Scenario unreachable; baseline remains selectable, no scenario shape |
| Lambda 0 | Safest minimizes physical distance; zero not replaced with default 2 |
| Same node 1 → 1 | Zero metrics, empty edges, null geometry, explicit zero-route row |
| Open saved scenario UUID | Loads edits only; Calculate is a separate action |
| Reload a Workspace URL | Opens that scenario and performs a fresh calculation, with a new result UUID |
| GET saved result by both UUIDs | Exact captured response; read does not recompute it |
| Change context / unknown UUID / network failure | Distinct error; no obsolete comparison, trace or result ID |
| Keyboard and 320/768/1280 widths | Focus visible, reset returns to edge field; long IDs wrap and tables scroll |

Example immutable read after recording UUIDs in PowerShell:

```powershell
$saved = Invoke-RestMethod "http://localhost:18000/api/v1/scenarios/$scenarioId/results/$resultId"
$saved.id
$saved.response.context.batch_fingerprint
```

Use actual UUIDs returned by the API, not this document's placeholders. Compare
two reads with the captured calculation; absence of a browser POST alone does
not prove inference was not run server-side. W14 checks DB publication counts
before/after immutable reads and restore.

For Houston use the committed road control route; do not call it final real ML
acceptance. For EU use coordinate presets / neutral and arrival-state targets.
Only shortest and exact-transition blocking are supported; no US overlay or EU
ML. The ordinary Compose path can demonstrate EU roads with unavailable analytics;
44,000-tonne analytics requires separately verified GISCO/Eurostat/GDACS bytes.
Missing data must remain explicit, not be filled with dev-mini observations.

## Automated clean-runner browser evidence

The existing `week14-routing` workflow runs on pinned Ubuntu 24.04 (supported
by Playwright 1.56.1) and also builds the frontend from its
fresh checkout and runs
[rehearse-week15-workspace.mjs](../../frontend/scripts/rehearse-week15-workspace.mjs)
in Chromium against the real Compose API/PostGIS/native module. No route
interception or fixture transport is used. It checks baseline, block/manual-zero,
saved GET and URL recalculation, no-exit, zero route, reset focus, uncaught errors
and three viewport widths. `week15-workspace-rehearsal` contains JSON and PNGs.
The subsequent original W14 capture/dump/empty-restore/CSV/UI checks are retained.

For a separately installed Playwright 1.56.1 environment, set
`W15_BROWSER_MODULE` to its `node_modules/playwright/index.mjs`,
`W15_FRONTEND_URL` to the actual frontend and optionally `W15_BROWSER_OUTPUT`,
then run `node frontend/scripts/rehearse-week15-workspace.mjs`. This script writes
demo scenarios, so use a disposable demo project. It never deletes DB contents.
It is not an assistive-technology certification or a second person's rehearsal.

## Developer setup without Docker

Check uv is installed before `uv sync --all-extras`; check your C++20 compiler
and generator before CMake. Follow [native build](../../cpp-router/README.md),
verify a nonempty CTest suite and the actual imported module path/capabilities.
Both Python and the module must use the same environment. Windows GCC also needs
runtime DLL discovery; multi-config generators need the Release output path.

A full API additionally needs external PostgreSQL/PostGIS, migrations/bootstrap,
the correct model artifact, feature source and scenario write/origin settings.
Those are described in README; building C++ alone cannot supply them. Without
PostGIS this is a limited developer/preview setup, not full W15 acceptance.

For the static frontend: Node 24, `npm ci`, set `VITE_API_MODE=api`,
`VITE_MAP_MODE=api`, `VITE_API_URL=http://localhost:8000/api/v1`, then
`npm run build`. Serve `frontend/dist` over HTTP, for example
`uv run python -m http.server 8080 --directory frontend/dist`. Match the API's
allowed origins to this exact URL. `npm run dev` is currently a placeholder;
`file://` and default mock builds do not demonstrate a working API.
