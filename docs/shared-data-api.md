# Shared Data API

This document describes the deployed demo data loop used by the team.

## Deployed Services

- Frontend: https://freight-radar-gogsim7-demo.website.yandexcloud.net
- API: https://bbavdps70dh169s5ns9r.containers.yandexcloud.net
- Database: Supabase PostgreSQL/PostGIS on the Free plan
- Runtime: Yandex Serverless Containers

The frontend and public GET endpoints are readable by everyone. Data writes are protected by
the `ADMIN_TOKEN` environment variable configured in Yandex Serverless Containers.

## Health Checks

Open these URLs after each deployment:

```text
https://bbavdps70dh169s5ns9r.containers.yandexcloud.net/health/live
https://bbavdps70dh169s5ns9r.containers.yandexcloud.net/api/v1/db/status
```

Expected database status:

```json
{"configured":true,"ok":true,"data_pack_count":2,"error":null}
```

## Public Read Endpoints

```text
GET /api/v1/demo-state
GET /api/v1/data-packs
GET /api/v1/freight/summary
GET /api/v1/hazards
GET /api/v1/risk/prediction
POST /api/v1/routes/compare
```

Routing contract references:

- request example: `contracts/examples/route-request.json`;
- REST comparison example: `contracts/examples/route-comparison.json`;
- C++/pybind result: `contracts/route-result-v0.md`;
- zone endpoint resolution: `contracts/zone-connector-v0.md`.

`GET /api/v1/demo-state` exports the current shared state as one JSON document. The same shape
can be edited and uploaded back through `PUT /api/v1/demo-state`.

## Download Current State

From the repository root:

```powershell
Invoke-RestMethod -Uri "https://bbavdps70dh169s5ns9r.containers.yandexcloud.net/api/v1/demo-state" -OutFile "C:\Users\names\Downloads\SIOMA\Projects\freight-disruption-radar\contracts\examples\demo-state-export.json"
```

Edit the exported file locally. Do not commit `demo-state-export.json`; it is intentionally
ignored. Commit only stable examples such as `contracts/examples/demo-state.json`.

## Upload Updated State

Set the admin token in the current PowerShell session:

```powershell
$token = "PASTE_ADMIN_TOKEN_HERE"
```

Upload the edited JSON:

```powershell
Invoke-RestMethod -Method Put -Uri "https://bbavdps70dh169s5ns9r.containers.yandexcloud.net/api/v1/demo-state" -Headers @{ "X-Admin-Token" = $token } -ContentType "application/json" -InFile "C:\Users\names\Downloads\SIOMA\Projects\freight-disruption-radar\contracts\examples\demo-state-export.json"
```

Expected response:

```json
{"status":"ok","data_pack_count":2,"hazard_count":1}
```

The upload replaces the whole demo state in one transaction. If any part fails validation or the
database write fails, the old state remains in place.

## Deploy API Changes

Build and push a new container image:

```powershell
docker build -f Dockerfile.api -t cr.yandex/crpflkofucc5p9ef51s2/freight-api:db-v4 .
docker push cr.yandex/crpflkofucc5p9ef51s2/freight-api:db-v4
```

In Yandex Cloud, create a new revision of `freight-api` with the pushed image. Keep these
environment variables configured:

```text
DATABASE_URL
ADMIN_TOKEN
```

`DATABASE_URL` must use the Supabase pooler host, not the direct `db.*.supabase.co` host.

## Secrets

Never commit:

- `ADMIN_TOKEN`
- Supabase password
- full `DATABASE_URL`
- Yandex or Supabase service keys

If the API returns `401`, check `X-Admin-Token`. If `/api/v1/db/status` returns `ok:false`,
check that `DATABASE_URL` uses the Supabase pooler connection string and that the password is
correct.
