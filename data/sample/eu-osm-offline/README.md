# EU offline routing fixture

13 nodes and 12 ordered road transitions from the actual Rotterdam→Duisburg
control path, OSM snapshot `2026-11-08T11:08:07Z`. This is a small normalized
subset of the full release, with a distinct `eu-osm-sample-*` graph version and
network release `2026110802`. It exercises loading, signed IDs, geometry and REST
without network access. It does not prove intercity routing/performance.

Node IDs are derived incoming-road/turn-history states, not original OSM IDs.
Physical coordinates and edge shapes are unaltered. Base risk is an unavailable
model placeholder, not an estimate of EU safety. `expected-route.json` lists the
physical ordered chain and sum of its lengths; full-graph restrictions and all
control routes are tested separately.

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
Full provenance: `data/packs/eu-nl-de-be-2024/routing/source.json`.
