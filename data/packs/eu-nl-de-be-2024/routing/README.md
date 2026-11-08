# EU OSM routing release

`eu-osm-corridor-20261108-56f41ba47f7c-v1`: 77,262 nodes and 84,654 directed edges.
Source: actual OpenStreetMap/Overpass snapshot `2026-11-08T11:08:07Z`, bbox
49.9,4.3,52.0,8.9. Query, URL, retrieval time, original byte count and SHA-256
are pinned in `source.json`. Source bytes are 70,402,501 bytes and stay under
ignored `data/raw/`; they are not included in Git or the API image.

`graph.tar.gz` is a bounded **normalized road data release**, 11,866,148 bytes,
not a raw OSM dump or compiled binary. It contains CSV graph arrays, physical
geometry, static restrictions, state-to-OSM provenance and a file checksum index.
Its exact SHA-256 is in `release.json`. Keeping this compact normalized release
in Git makes offline clean-clone routing reproducible despite a mutable upstream
response. This is an explicit refinement of the original plan's external-artifact
proposal; no unconfigured external hosting is required.

## Road profile

Motorway/trunk and their links; static motorcar/motor_vehicle/access rules;
oneway/reverse/roundabout direction. Conditional access/direction roads are
excluded. Shape-only intermediate points are contracted inside a way while all
real geometry and physical length remain. Shared junctions and restriction via
nodes remain. The builder uses stable signed-int64 hashes with collision checks.

Static node-via and way-via `no_*`/`only_*` restrictions are compiled into an
ordinary directed GraphSnapshot. A node represents arrival over an OSM road
segment plus the relevant restriction history. An edge traverses exactly the
next real segment and retains its physical geometry/length. Derived IDs identify
these states/transitions; **they are not OSM node IDs**. Original OSM node/way
identity is retained in `turn-states.json`/`osm_way_id`. No fake zero-length
connectors or alternate Python shortest-path algorithm is introduced.

The initial node-only topology failed a real via-way restriction audit. Keeping
the complete legal alternatives required this producer-side state compilation;
simply dropping the restricted road was rejected because it disconnected the
control route. Unit tests distinguish a prohibited approach from another legal
approach over the same via road. The C++ router and database schema stay the same.

This is a representative **static major-road POC**, not full HGV navigation:
weight/height/commodity/time-dependent restrictions are outside the profile.
One source restriction is conditional on weight >3.5; it is not modelled as an
unconditional motorcar prohibition. Neither HGV compliance nor an observed
Eurostat shipment path is asserted. Base-risk zero fulfils the frozen numeric
contract; EU probabilities/ML/safest are explicitly unavailable.

## Reproduce and run

From the repository root after installing README dependencies:

```powershell
uv run python -m scripts.materialize_eu_graph --output data/processed/eu-routing-v1
$env:ROUTING_EU_GRAPH_MANIFEST = "$(Get-Location)/data/processed/eu-routing-v1/manifest.yaml"
$env:ROUTING_GEOMETRY_SOURCE = 'file'
uv run uvicorn backend.app.main:app --port 8000
```

Build frontend with `VITE_API_URL=http://127.0.0.1:8000/api/v1`, serve `frontend/dist`
and open `/map.html?data_pack=eu-nl-de-be-2024`. The existing map offers the same
API catalog, representative route presets and explicit node-ID inputs. Only packs
whose graph is ready can be selected. EU has no US hazard/freight overlays.
Without `ROUTING_EU_GRAPH_MANIFEST`, default MVP startup does not load this graph.
Explicitly configured missing/corrupt files fail with a diagnostic.

API image includes this normalized archive and materializer. Example:

```sh
docker run --rm -p 8000:8000 \
  -e ROUTING_EU_GRAPH_MANIFEST=/tmp/eu/manifest.yaml \
  -e ROUTING_GEOMETRY_SOURCE=file freight-radar-api \
  sh -ec 'python -m scripts.materialize_eu_graph --output /tmp/eu; exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000'
```

For a source rebuild, preserve the original pinned raw response, then run:

```sh
uv run python -m scripts.fetch_eu_osm --output data/raw/week-10-eu/osm.json
uv run python -m scripts.build_eu_osm_graph --input data/raw/week-10-eu/osm.json --source data/packs/eu-nl-de-be-2024/routing/source.json --output data/processed/eu-rebuilt
uv run python -m scripts.verify_eu_routes --manifest data/processed/eu-rebuilt/manifest.yaml --output build/eu-route-report.json --iterations 30
uv run python -m scripts.package_eu_graph --graph data/processed/eu-rebuilt --output build/eu-rebuilt-package
```

An upstream response with different bytes is rejected. Historical Overpass queries
timed out during acquisition; the successful captured current snapshot is stated
honestly. Do not silently replace it with a new response under the same version.
The archive is the offline distribution source; byte-for-byte raw retrieval from
the future upstream service is not guaranteed.

Small `data/sample/eu-osm-offline` has its own graph version/release, 13 nodes and
12 edges, and is only a CI correctness fixture. It is not the full corridor.
Freight/GDACС/GISCO releases in PR #30/#31 retain their separate provenance.
Country-level connectors/assignments need reviewed persistent policy identity;
they are not inferred from these road endpoints.

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
[ODbL](https://opendatacommons.org/licenses/odbl/). Derived road data retains ODbL.
Profile semantics: [oneway](https://wiki.openstreetmap.org/wiki/Key:oneway),
[turn restrictions](https://wiki.openstreetmap.org/wiki/Relation:restriction).
