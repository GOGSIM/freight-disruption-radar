# EU offline routing fixture

25 states and 23 transitions built from 12 physical road segments of Rotterdam→Duisburg
control path, OSM snapshot `2026-11-08T11:08:07Z`. This is a small normalized
subset of the full release, with a distinct `eu-osm-sample-*` graph version and
network release `2026110804`, graph version `*-v2`. It exercises neutral coordinate
starts, arrival-state sets, loading, signed IDs, geometry and REST
without network access. It does not prove intercity routing/performance.

Node IDs identify neutral starts or incoming-road/turn-history states.
The checksummed sidecar maps them to physical OSM nodes.
Physical coordinates and edge shapes are unaltered. Base risk is an unavailable
model placeholder, not an estimate of EU safety. `expected-route.json` lists the
physical ordered chain and sum of its lengths; full-graph restrictions and all
control routes are tested separately. Nonlinear restriction and multiple-approach
regressions are in `etl/tests/test_eu_turn_endpoints.py` and run with native CI.

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
Full provenance: `data/packs/eu-nl-de-be-2024/routing/source.json`.
