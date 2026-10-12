# Houston downtown OSM routing sample

This data pack is a compact, deterministic extract of real OpenStreetMap road
topology in downtown Houston (bbox `29.748,-95.377,29.758,-95.365`). It was
retrieved through the Overpass API at the timestamp recorded in
`manifest.yaml`, then clipped to a 350-node connected component by
`scripts/build_osm_sample.py`.

The committed `osm-extract.json` is the provenance artifact. Its SHA-256 is
recorded in the manifest. `road_nodes.csv` and `road_edges.csv` are derived
routing inputs; the latter preserves OSM way IDs, road classes, direction, and
ordered WGS84 geometry for every directed edge.

OpenStreetMap data is © OpenStreetMap contributors and is available under the
[Open Data Commons Open Database License](https://www.openstreetmap.org/copyright).
