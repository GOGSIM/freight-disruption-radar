# W17 endpoint discovery: search, resolve and capabilities

Implementation candidate in the cumulative Draft PR. Public schemas are in
[OpenAPI](../../contracts/openapi-v1.json). The [D1 drafts](../../contracts/drafts/README.md)
remain the design history. Participant 1 supplied address pairs, coverage and
proposed test thresholds in [PR #69, pinned head](https://github.com/GOGSIM/freight-disruption-radar/tree/3d466c8fdcda11a144fdc93408a15791e6369d76/docs/planning/week-17-participant-1-part1).
Participant 3 confirmed isolated testing; participant 2's acceptance, joint UI/map
acceptance and production policy activation remain pending. Prepared offline
inputs do not establish HTTP/native/live outcomes by themselves.

## Configuration and lifecycle

`GEOCODING_PROVIDER=off` is the default. `dev-mini` uses a local, explicitly synthetic
catalog with nodes 1 and 6 even when Photon is off. Enable real-pack search explicitly
with `GEOCODING_PROVIDER=photon`. `GEOCODING_PROVIDER_URL` is a server origin, default
`https://photon.komoot.io`; only HTTPS or loopback HTTP are allowed. Credentials,
path/query/fragment and redirects are rejected. URL configuration never comes from
the browser. No Nominatim fallback is installed.

Defaults: total deadline 5 seconds (configurable up to 10), connect at most 1 second;
response 256 KiB / 50 raw features; at most 5 candidates. Cache: 256 entries, positive
TTL 300 seconds, empty TTL min(30, configured TTL). Single-flight and a process-wide
1 request/second limiter use one service per event loop/worker; no automatic retries.
429 cooldown uses Retry-After seconds/date, bounded to 1–60 seconds (invalid →2).
These are application settings, not an official provider quota. See [.env.example](../../.env.example).

One async service is created in FastAPI lifespan and closed at shutdown. Import,
`create_app` and capabilities do not perform public searches. The client ignores
environment proxy configuration. Invalid geocoder settings disable real search with
a sanitized 503 while liveness, demo catalog and independent routing remain available.
An explicit settings mapping/factory can be injected into `create_app` for offline tests.

[Photon demo terms](https://github.com/komoot/photon#demo-server), checked 23 November
2026, allow moderate use, permit throttling and do not promise availability. For a
multiworker/public deployment a shared quota or a separately configured provider is
required. Automatic suites use MockTransport, not repeated public requests.

## Search

`GET /api/v1/geocoding/search?data_pack=dev-mini&q=terminal%20a&lang=en&limit=5`

- Required `data_pack`: known pack, nonempty, up to 100 characters. Unknown →404.
- Required `q`: NFKC, trim/collapse spaces, 3–200 characters after normalization,
  no control characters. Invalid →422 before any provider request.
- Optional `limit`: 1–5, default 5; `lang`: en/ru/de/nl/fr, default en.
- Response has `data_pack`, normalized `query`, `provider` and `candidates`.
  Candidates have opaque `id`, plain-text `label`, `lat`, `lon`, `source` with
  provider/object ID/attribution, bbox `coverage` and `synthetic`.

```json
{
  "data_pack": "dev-mini",
  "query": "terminal a",
  "provider": "demo-catalog",
  "candidates": [{
    "id": "demo:dev-mini:1",
    "label": "Учебный терминал A · синтетический объект",
    "lat": 29.75,
    "lon": -95.4,
    "source": {"provider":"demo-catalog","object_id":"1","attribution":"Freight Disruption Radar synthetic fixture","attribution_url":null},
    "coverage": "inside",
    "synthetic": true
  }]
}
```

The server chooses coverage and sends a bbox to Photon, then post-filters returned
coordinates. Search can work without DB/native using trusted pack metadata; it does
not promise a route or a valid snap. An empty result is 200 `candidates:[]`.
The client must explicitly choose a candidate; a candidate ID is not a router ID.
Changing text/pack invalidates selection/resolve; swapping endpoints requires a new
directed route calculation. Labels must be rendered as plain text.

## Explicit endpoint policy

**There are no built-in approved snap thresholds, including for demo.** Coordinate
requests through resolve, baseline, scenario or diagnostics require a matching
operator policy in `ROUTING_ENDPOINT_POLICIES_JSON`. An empty list, the default,
returns 503 `endpoint_policy_unavailable` for coordinate requests. Existing ID-only
routes continue to validate membership without a snap threshold. This also means
older frontend forms that submit coordinates require explicit policy configuration.

The JSON value is a list of trusted policies with exactly `data_pack`, `graph_version`,
canonical positive string `network_release_id`, `version`, WGS84 bbox
`[minLon,minLat,maxLon,maxLat]` and positive finite `max_snap_distance_m`.
Duplicate packs or invalid configuration fail closed for coordinates. Policy identity
must match the loaded graph; no fallback to CONNECTOR_MAX_DISTANCE_M is used.

Example **synthetic test configuration**, not an approved production threshold:

```powershell
$env:ROUTING_ENDPOINT_POLICIES_JSON = '[{"data_pack":"dev-mini","graph_version":"dev-mini-v1","network_release_id":"1","version":"test-snap-v1","bbox":[-95.41,29.74,-95.33,29.78],"max_snap_distance_m":100}]'
```

Set it in the dedicated API process environment before startup, or supply the reviewed
value to Compose. Do not overwrite a personal `.env` or shared database. Participant
1 supplied Houston 500 m / EU 1000 m proposals under `w17-p1-test-bbox-v1`, with
coverage/address measurements. Participant 3 confirmed using these only in an
isolated test environment. Participant 2's review and production activation are
separate open decisions. The EU Duisburg control requires 508.337 m. New policy
version/coverage forms a separate cache identity.

## Resolve and routing boundary

`POST /api/v1/route-endpoints/resolve` requires the selected pack, expected
`graph_version`, string `network_release_id`, `endpoint_policy_version` and two
coordinates. Coordinates must be JSON numbers, finite and in WGS84 ranges; booleans
and numeric strings are rejected on both the new API and existing route requests.

```json
{
  "data_pack":"dev-mini",
  "graph_version":"dev-mini-v1",
  "network_release_id":"1",
  "endpoint_policy_version":"test-snap-v1",
  "origin":{"lat":29.75,"lon":-95.4},
  "destination":{"lat":29.75,"lon":-95.34}
}
```

The result includes the same identity, `valid` and both endpoint resolutions:
input, snapped coordinate, unrounded Haversine distance, configured maximum,
physical node ID, all permitted `node_ids`, mode and nullable reason. Bbox is an
inclusive preliminary filter. The nearest endpoint uses the existing deterministic
tie rule. Distance equal to the limit is accepted; a greater distance is rejected.
The server does not search for a farther endpoint to manufacture a connected route.
The bbox applies to the original coordinate: an endpoint outside it is allowed
when the original is inside and the distance is within policy. Neither the graph
nor route is clipped. An original coordinate outside is rejected even beside a road.
Changing this meaning requires a separate decision and a new policy version.

EU origin is a neutral start; destination includes the complete arrival-state set,
including neutral. Preserve string IDs without converting them to JS Number. Send
original coordinates to the current `/routes/compare`, not just `node_ids[0]`.
The existing Scenario and Diagnostic network-release integer fields are unchanged.

The same pure validation protects baseline, scenario and diagnostics before inference,
native calls or result persistence. Rejected input creates no result. Valid endpoints
with no directed path retain existing unreachable semantics; scenario 404 keeps its
saved result and X-Scenario-Result-ID. Zero routes retain zero metrics/null geometry.
Saved result GET is historical and is not recalculated under a new snap policy.
It does not require a currently available model or native router. It still requires
the existing Scenario API environment/Origin gate and database: disabling that API
or losing the database returns 503. By contrast, the legacy Workspace scenario/request
URL intentionally calculates a fresh result on reload; it is not a historical result
link. The unified W17 shell must not silently publish a result during URL restoration.

Optional headers on `/routes/compare` and `/routes/compare-diagnostics`:
`If-Routing-Graph-Version`, `If-Routing-Network-Release`,
`If-Endpoint-Policy-Version`. Supplied stale identity is 409; malformed values are
422. Without headers legacy ID requests retain their behavior; coordinates still
require the current policy. These additive preconditions are implemented as a
reviewable candidate; external contract acceptance is not implied.

## Capabilities and errors

`GET /api/v1/data-packs/{id}/capabilities` uses the D1 shape: `id`, routing-only
`ready`, `graph`, `coverage`, nullable `endpoint_policy` and independent capabilities
for routing, analytics, ML, scenario read/write/blocking/manual_risk and geocoding.
Known partial environments return 200; unknown pack returns 404.

No inference, training, import, public address probe or dummy scenario write occurs.
Native self-checks use an already loaded graph and are cached per graph identity.
DB observation is read-only with a 1-second response budget and 10-second cache.
DB metadata alone does not prove an analytics context, EU release completeness,
PostGIS geometry compatibility or successful scenario write: these remain `unknown`
until separately verified. Houston/EU ML guards remain in effect.

In particular, EU `analytics=unknown / eu_releases_not_verified` means this cheap
observation has not verified the selected release set. It does **not** mean that
the import is absent or that `/international` must fail. A successful GET of
`/api/v1/international` separately validates that response's pinned releases,
period, completeness and layers. The client may display that selected dataset as
loaded, with its release identity, while retaining the independent capability
observation. It must not promote all analytics contexts to ready or share layers
with another graph/network release. Missing data (409) and dependency failure
(503) remain distinct from an unprobed capability.

UI handoff: map stable reason codes to readable messages; `reasons[].message` can
equal the technical code and is not a localized UI string. Suggested labels:
`geocoder_not_configured` = search disabled in this environment;
`eu_releases_not_verified` = analytics readiness not checked yet, open Analytics;
`eu_ml_not_validated` = no validated EU ML model. Keep codes and graph/release IDs
in diagnostics. A zero base graph risk is not a validated safety prediction.

The `interactive` origin phase leaves an explicitly chosen `off`/`photon` mode
running for manual use, reporting the observed configuration without a public
probe. It defaults to off and does not alter production defaults. The bounded
`live` phase still turns Photon off in `finally`. See the
[isolated startup commands](../../README.md#изолированная-проверка-w17-origin).

For rejected coordinates, use `resolution.origin/destination.input`, `snapped`,
`snap_distance_m`, `max_snap_distance_m` and `reason.code` to explain the refusal.
`snapped` on an invalid endpoint is diagnostic, not an accepted route point;
`node_ids` remains empty. Demo clicks at 29.769131994115043,-95.38543786668535 and
29.755447257775813,-95.36125785612407 are 533.67 and 617.76 metres from admissible
endpoints, exceeding the explicit 500-metre test limit. Both are inside the bbox.
Street tiles or nearby line segments do not change endpoint admission. Preserve
the originals, explain the measured distances and offer the synthetic catalog;
do not silently move a click or raise the limit. The known catalog pair is
29.75,-95.4 to 29.75,-95.34; it is not evidence of real Houston access roads.

Unverified PostGIS geometry keeps routing `unknown / geometry_not_verified`.
With a successful native self-check, callable `scenario_path`, an enabled Scenario
API, an allowed Origin and observed DB availability, blocking remains `unknown`
with `write_not_verified` and `geometry_not_verified`: the client may explicitly
request a block or polygon selection, and the server still validates the action.
Missing/failed native or a missing/non-callable `scenario_path` keeps blocking
unavailable. Geometry uncertainty never masks native failure, and neither DB
metadata nor this admission marks scenario writes ready.

Photon configured but not recently observed is `unknown`; success/empty marks it
available for 60 seconds, errors/cooldown explain unavailability. Cache hits do not
renew network evidence. Missing policy is null and called out in coverage.note.

| Outcome | Status / reason |
|---|---|
| Empty valid search | 200, empty candidates |
| Unknown pack | 404 unknown_data_pack |
| Known missing resolve graph | 503 graph_not_loaded |
| No active policy | 503 endpoint_policy_unavailable |
| Stale graph/network/policy | 409 graph_identity_mismatch or endpoint_policy_identity_mismatch |
| Bad query / strict coordinate / extra fields | 422 invalid_request |
| Outside bbox / excessive snap | 422 endpoint_rejected with both sides in details.resolution |
| Local or upstream throttle | 429 rate_limited with Retry-After |
| Timeout/connect/5xx/malformed/oversized | 503 geocoder_timeout/geocoder_unavailable/geocoder_bad_response |

All errors use ApiErrorEnvelope and X-Request-ID. X-Scenario-Result-ID and Retry-After
are exposed for cross-origin development. Provider INFO URL logs and API access logs
for the search path (including trailing-slash redirects) omit query strings. No full
addresses or provider response bodies are written by the adapter.

The Day 3 proxy candidate forwards `/api/v1` and health paths on the frontend
origin, preserving backend statuses, identity/result/retry headers and browser Origin.
Gateway-only failures are 502/504 JSON with `details.source=gateway`; they are not
backend readiness responses. Default snap policies remain empty. Participant 1's
`w17-p1-test-bbox-v1` is for explicitly isolated testing, with participant 2's
acceptance still pending. Build and API consumers now share the base normalizer;
relative Scenario requests and explicit absolute development overrides are supported.
Shared frontend review and joint UI/map acceptance remain open team gates.
See the [Day 2 plan](../planning/week-17-participant-3-day-2-plan.md)
for ownership, acceptance and manual live prerequisites.

The isolated `native` verifier checks real PostgreSQL constraints, MVP isolation,
installed DB catalog, and rejected demo coordinates with a valid ML context and
unchanged publication counts. W14/MVP SQL fixtures use an ownership-marked,
migrations-only database in the same dedicated PostGIS project; they do not mix
generated identities with the application's pinned IDs or repair its sequences.
`degraded` captures its own immutable success and
unreachable outcomes before dependency failures, checks historical reads without
model/native, and restores a ready API in `finally`. These checks do not imply
backup/restore, full EU analytics, provider availability or joint UI acceptance.
The opt-in `live` phase prints each completed pair's selected provider evidence,
actual coordinates, snap distances, graph/network/policy identity, forward/reverse
statuses and distances. A later failure does not erase earlier pair output. Use a
bounded manual session; cache hits and historical candidates are not new network
observations. Never change the provider, timeout or policy just to obtain a pass.

## Address smoke matrix v2

`--phase houston` replays the recorded D4 candidates through the current frontend
origin and C++ backend, with Photon off. Its four positive cases are `hou-1`,
`hou-ymca-cathedral` (YMCA, 808 Pease Street → Co-Cathedral, 1111 Saint Joseph Parkway),
`eu-1` and `eu-2`. The original YMCA → 1600 Smith Tunnel Entrance case is preserved
separately as `hou-2-d4-unreachable`: valid resolve, native unreachable 404 in both
directions. A different 404, endpoint rejection or service error fails the check.
The [recorded fixture](../../backend/tests/fixtures/geocoding/w17-address-smoke-v2.json)
keeps D4 provenance; P1 measurements and the historical D4 failed positive gate are
unchanged. Replaying candidates is not a new provider observation.

For a focused fresh check, add `--live-case hou-ymca-cathedral` to `--phase live`,
using the same explicitly isolated project, ports and full `--p1-ref` as `config`.
`--live-case` is repeatable; omission selects all four positive cases. Empty,
duplicate and unknown selections cannot pass. Each forward route must have
different physical endpoints, finite positive distance, edges and valid LineString
geometry. Original coordinates, inclusive bbox, snap threshold and identity are
checked; both directions resolve independently, preserving EU arrival-state sets.
Reverse reachability is observed separately and never assumed from offline data.

The live phase recreates its dedicated API worker (empty geocoder cache), searches
each normalized query once, prints candidates and requires explicit selection.
The focused case makes at most two public searches, with a 1.05-second pause;
the complete matrix allows at most eight. The session, including candidate input,
is bounded to ten minutes. Timeout, 429, 503, empty search or a failed positive
route stops it, with no retry, candidate substitution after routing or Nominatim
fallback. Completed pair output survives later failure. Photon is disabled and
readiness checked in `finally`. Provider failure leaves the live gate open.

The selected objects are address/building POIs; their road snaps do not certify
vehicle entrances. Participant 3 may independently verify this technical demo;
joint UI/map acceptance and participant 1/2 review remain separate gates.

Focused verification on 25 November 2026 (Moscow): fresh Photon selections
`W:308817163` → `W:182189009` retained the recorded coordinates, resolved to
physical endpoints `6905285054` → `152700521` with snaps 119.730 / 291.880 m,
and produced 200 / 261.309 m / 10 edges / 11 geometry points. Reverse was 404
unreachable. Exactly two searches, no retries; Photon was restored to off and
API readiness passed. This is one fresh pair plus three recorded D4 positive
replays, not four fresh Photon pairs on this source version. Browser manual
A/B exchange, negative 404 and outside-bbox 422 cleared the old route and metrics;
zero-length displayed 0 m. No frontend source change was needed.

Use free ports and a new dedicated project; this is the command shape used for
the focused verification (fetch the pinned PR #69 object first):

```powershell
$smoke = @('--project', 'fdr-w17-p3-d3-houston-smoke',
  '--frontend-port', '18090', '--api-port', '18010', '--postgres-port', '15440',
  '--p1-ref', '6c82b00121f1502112190c8acb393a794f0ee144')
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase config @smoke
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase houston @smoke
uv run --frozen --no-sync python -m scripts.verify_w17_origin --phase live --live-case hou-ymca-cathedral @smoke
```
