# EU OSM routing release

`eu-osm-corridor-20261108-56f41ba47f7c-v2`: 148,844 states and 162,787 directed edges.
Source: actual OpenStreetMap/Overpass snapshot `2026-11-08T11:08:07Z`, bbox
49.9,4.3,52.0,8.9. Query, URL, retrieval time, original byte count and SHA-256
are pinned in `source.json`. Source bytes are 70,402,501 bytes and stay under
ignored `data/raw/`; they are not included in Git or the API image.

`graph.tar.gz` is a bounded **normalized road data release**, 22,975,930 bytes,
not a raw OSM dump or compiled binary. It contains CSV graph arrays, physical
geometry, static restrictions, state-to-OSM provenance and a file checksum index.
Its exact SHA-256 is in `release.json`. Keeping this compact normalized release
in Git makes offline clean-clone routing reproducible despite a mutable upstream
response. This is an explicit refinement of the original plan's external-artifact
proposal; no unconfigured external hosting is required.
The package limit is 25 MB. Version 2 includes neutral origin states and their real
first-segment transitions. Its graph/release/policy identities differ from v1;
an existing v1 output directory must not be overwritten in place.

## Road profile

Motorway/trunk and their links; static motorcar/motor_vehicle/access rules;
oneway/reverse/roundabout direction. Conditional access/direction roads are
excluded. Shape-only intermediate points are contracted inside a way while all
real geometry and physical length remain. Shared junctions and restriction via
nodes and actual via-way entry/exit intersections remain. The builder uses stable
signed-int64 hashes with collision checks.

Static node-via and way-via `no_*`/`only_*` restrictions are compiled into an
ordinary directed GraphSnapshot. A node represents arrival over an OSM road
segment plus the relevant physical-edge restriction prefix, or a neutral start
at a physical OSM node. An edge traverses exactly the
next real segment and retains its physical geometry/length. Derived IDs identify
these states/transitions; **they are not OSM node IDs**. Original OSM node/way
identity is retained in `turn-states.json`/`osm_way_id`. No fake zero-length
connectors or alternate Python shortest-path algorithm is introduced.

The initial node-only topology failed a real via-way restriction audit. Keeping
the complete legal alternatives required this producer-side state compilation;
simply dropping the restricted road was rejected because it disconnected the
control route. Unit tests distinguish a prohibited approach from another legal
approach over the same via road. Via-way rules activate at the exact incoming
segment and follow the actual directed via chain, including same-way continuations.
The common C++ engine has additive destination-set search methods; existing scalar
methods, REST shapes, GraphSnapshot arrays and database schema stay the same.

Coordinate origins select the neutral state, so no previous turn is invented.
Coordinate destinations accept every arrival state of the selected physical node.
One native Dijkstra/A* search finds the optimum among these states. Nodes at the
same coordinates with different OSM identities remain separate. Explicit node IDs
continue to address exact graph states. Checksums cover the turn-state sidecar.
Independent route auditing uses original relation member geometry, not the compiled
restriction matcher. Unit cases include unrelated intersections, same-way bypasses,
different arrival approaches and mandatory continuations outside this road profile.

Via-way relations with more than one physical junction at an entry, intermediate
boundary or exit are rejected before graph publication. This includes multiple
exit locations across `to` members. The independent auditor rejects them too,
even for a route ending before the first exit. The pinned snapshot has 189
applicable motorcar via-way relations; none has an ambiguous boundary. This
validation does not change the published v2 graph or its checksums.

This is a representative **static major-road POC**, not full HGV navigation:
weight/height/commodity/time-dependent restrictions are outside the profile.
One source restriction is conditional on weight >3.5; it is not modelled as an
unconditional motorcar prohibition. Neither HGV compliance nor an observed
Eurostat shipment path is asserted. Base-risk zero fulfils the frozen numeric
contract; EU probabilities/ML/safest are explicitly unavailable.

## Reproduce and run

From the repository root after installing README dependencies:

```powershell
uv run python -m scripts.materialize_eu_graph --output data/processed/eu-routing-v2
$env:ROUTING_EU_GRAPH_MANIFEST = "$(Get-Location)/data/processed/eu-routing-v2/manifest.yaml"
$env:ROUTING_GEOMETRY_SOURCE = 'auto'
uv run uvicorn backend.app.main:app --port 8000
```

Build frontend with `VITE_API_URL=http://127.0.0.1:8000/api/v1`, serve `frontend/dist`
and open `/map.html?data_pack=eu-nl-de-be-2024`. The existing map offers the same
API catalog, coordinate route presets and node-ID or `lat, lon` inputs. Only packs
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

Small `data/sample/eu-osm-offline` has its own graph version/release, 25 states and
23 edges, and is only a CI correctness fixture. It is not the full corridor.
Freight/GDACС/GISCO releases in PR #30/#31 retain their separate provenance.
Country-level connectors/assignments need reviewed persistent policy identity;
they are not inferred from these road endpoints.

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
[ODbL](https://opendatacommons.org/licenses/odbl/). Derived road data retains ODbL.
Profile semantics: [oneway](https://wiki.openstreetmap.org/wiki/Key:oneway),
[turn restrictions](https://wiki.openstreetmap.org/wiki/Relation:restriction).
