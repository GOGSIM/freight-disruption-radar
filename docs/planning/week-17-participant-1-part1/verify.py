"""Offline W17 part 1 evidence. stdlib only; no API, native route or DB claims.

Run: python3 verify.py --repo /path/to/repo --output measurements.json
Reads pinned files in repo; --check compares saved evidence without writing.
"""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import defaultdict, deque
from pathlib import Path
import tarfile

HERE = Path(__file__).resolve().parent


def require(condition, message="Evidence validation failed"):
    if not condition:
        raise ValueError(message)


def validate_catalog(catalog):
    points, pairs = catalog["points"], catalog["pairs"]
    ids = [p["id"] for p in points]
    require(len(ids) == len(set(ids)), "Duplicate point ID")
    by_id = {p["id"]: p for p in points}
    for point in points:
        for key, limit in (("lat", 90), ("lon", 180)):
            value = point[key]
            require(type(value) in (int, float) and math.isfinite(value)
                    and abs(value) <= limit, "Invalid coordinate: " + point["id"])
        require(point["pack"] in ("dev-mini", "osm-houston-downtown", "eu-nl-de-be-2024"),
                "Unknown pack")
        require(all(point.get(k, "").startswith("https://") for k in
                    ("address_source", "coordinate_source")), "Missing public source")
    pair_ids = [p["id"] for p in pairs]
    require(len(pair_ids) == len(set(pair_ids)), "Duplicate pair ID")
    for pair in pairs:
        require(pair.get("purpose") in ("nonzero_route", "zero_length_regression"), "Unknown pair purpose")
        require(pair["origin"] in by_id and pair["destination"] in by_id, "Unknown pair endpoint")
        require(by_id[pair["origin"]]["pack"] == by_id[pair["destination"]]["pack"],
                "Cross-pack pair")


def coverage(graphs):
    features = []
    for pack, graph in graphs.items():
        for field, kind in (("bbox", "declared_search_bbox"), ("extent", "graph_node_extent")):
            w, s, e, n = graph[field]
            features.append({"type": "Feature", "properties": {
                "data_pack": pack, "graph_version": graph["graph_version"], "kind": kind,
                "guarantees_routability": False,
                "status": "measured_extent" if field == "extent" else "proposed_bbox_gate"},
                "geometry": {"type": "Polygon", "coordinates": [[[w,s],[e,s],[e,n],[w,n],[w,s]]]}})
    return {"type": "FeatureCollection", "features": features}


def compare_evidence(path, actual):
    require(json.loads(path.read_text(encoding="utf-8")) == actual,
            "Saved evidence differs: " + str(path))


def haversine(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 6371000 * 2 * math.atan2(math.sqrt(h), math.sqrt(1-h))


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode())))


def load_graph(repo, pack):
    if pack == "eu-nl-de-be-2024":
        base = repo / "data/packs" / pack / "routing"
        release = json.loads((base / "release.json").read_text(encoding="utf-8"))
        archive = base / "graph.tar.gz"
        require(hashlib.sha256(archive.read_bytes()).hexdigest() == release["archive_sha256"], "Snapshot invariant failed")
        with tarfile.open(archive) as tar:
            files = {name: tar.extractfile(name).read() for name in
                     ("road_nodes.csv", "road_edges.csv", "turn-states.json", "graph-files.json",
                      "manifest.yaml", "restrictions.json")}
        # Check the published archive member digest index as well as outer archive.
        index = json.loads(files["graph-files.json"])
        for name, digest in index["sha256"].items():
            require(hashlib.sha256(files[name]).hexdigest() == digest, "Archive member mismatch: " + name)
        nodes, edges = rows(files["road_nodes.csv"]), rows(files["road_edges.csv"])
        require(len(nodes) == index["node_count"] and len(edges) == index["edge_count"], "Snapshot invariant failed")
        states = json.loads(files["turn-states.json"])
        graph_version = release["graph_version"]
        bbox = [4.3, 49.9, 8.9, 52.0]
        release_id = "2026110803"
    else:
        base = repo / "data/sample" / pack
        nodes, edges = rows((base/"road_nodes.csv").read_bytes()), rows((base/"road_edges.csv").read_bytes())
        states = None
        graph_version = "dev-mini-v1" if pack == "dev-mini" else "osm-houston-downtown-20261012"
        bbox = [-95.4, 29.75, -95.34, 29.77] if pack == "dev-mini" else [-95.377,29.748,-95.365,29.758]
        release_id = "1" if pack == "dev-mini" else "2026101201"
    positions = {n["node_id"]: (float(n["lat"]),float(n["lon"])) for n in nodes}
    groups = defaultdict(list)
    endpoints = []
    if states:
        require(set(states) == set(positions), "Snapshot invariant failed")
        for nid, state in states.items():
            groups[state["osm_node_id"]].append(nid)
        for physical, ids in groups.items():
            starts = [nid for nid in ids if states[nid]["kind"] == "start"]
            require(len(starts) == 1 and len({positions[nid] for nid in ids}) == 1, "Snapshot invariant failed")
            endpoints.append((physical, starts[0], positions[starts[0]], sorted(ids,key=int)))
    else:
        endpoints = [(int(nid),nid,p,[nid]) for nid,p in positions.items()]
    adjacency = defaultdict(list)
    for edge in edges:
        require(edge["from_node"] in positions and edge["to_node"] in positions, "Snapshot invariant failed")
        adjacency[edge["from_node"]].append(edge["to_node"])
    extent = [min(p[1] for p in positions.values()), min(p[0] for p in positions.values()),
              max(p[1] for p in positions.values()), max(p[0] for p in positions.values())]
    return dict(pack=pack,graph_version=graph_version,network_release_id=release_id,
                bbox=bbox,extent=extent,node_count=len(nodes),edge_count=len(edges),
                endpoint_count=len(endpoints),endpoints=endpoints,adjacency=adjacency)


def snap(graph, lat, lon):
    e = min(graph["endpoints"],key=lambda e:(haversine((lat,lon),e[2]),e[0]))
    w,s,east,n = graph["bbox"]
    return dict(lat=lat,lon=lon,inside_bbox=w<=lon<=east and s<=lat<=n,
                physical_node_id=str(e[0]),origin_node_id=e[1],target_node_ids=e[3],
                snapped_lat=e[2][0],snapped_lon=e[2][1],
                snap_distance_m=round(haversine((lat,lon),e[2]),6))


def require_pair_kind(pair, origin, destination):
    same = origin["physical_node_id"] == destination["physical_node_id"]
    if pair["purpose"] == "nonzero_route":
        require(not same, "Primary pair snaps to the same endpoint: " + pair["id"])
    else:
        require(same, "Zero-length fixture no longer shares an endpoint")
    return same


def reachable(graph, origin, targets):
    # Directed connectivity audit only: does not compute distances or route geometry.
    seen, queue = {origin}, deque([origin])
    targets = set(targets)
    while queue:
        node = queue.popleft()
        if node in targets:
            return True
        for target in graph["adjacency"][node]:
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--coverage-output",type=Path)
    parser.add_argument("--check",action="store_true",help="Compare both checked-in JSON artifacts; write nothing")
    args = parser.parse_args()
    if args.check and (args.output or args.coverage_output):
        parser.error("--check cannot be combined with output paths")
    if not args.check and not args.output:
        parser.error("provide --output or --check")
    source_blobs = json.loads((HERE/"source-blobs.json").read_text(encoding="utf-8"))
    for path, expected in source_blobs.items():
        raw = (args.repo/path).read_bytes()
        actual = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        require(actual == expected, f"Baseline mismatch: {path}")
    catalog = json.loads((HERE/"address-inputs.json").read_text(encoding="utf-8"))
    validate_catalog(catalog)
    graphs = {p:load_graph(args.repo,p) for p in ("dev-mini","osm-houston-downtown","eu-nl-de-be-2024")}
    measured = {}
    for p in catalog["points"]:
        measured[p["id"]] = dict(p, **{"measurement":snap(graphs[p["pack"]],p["lat"],p["lon"])})
    pairs = []
    for pair in catalog["pairs"]:
        a,b = measured[pair["origin"]],measured[pair["destination"]]
        require(a["pack"] == b["pack"], "Snapshot invariant failed")
        am,bm = a["measurement"],b["measurement"]
        same = require_pair_kind(pair, am, bm)
        pairs.append(dict(pair, same_physical_endpoint=same, directed_reachable=reachable(graphs[a["pack"]],am["origin_node_id"],bm["target_node_ids"]),
                          reverse_reachable=reachable(graphs[a["pack"]],bm["origin_node_id"],am["target_node_ids"])))
    for pair in pairs:
        require(pair["directed_reachable"], "Primary direction is unreachable: " + pair["id"])
    controls = json.loads((args.repo/"data/packs/eu-nl-de-be-2024/routing/control-routes.json").read_text(encoding="utf-8"))
    for name,p in controls["endpoints"].items():
        m=snap(graphs["eu-nl-de-be-2024"],*p["requested_lat_lon"])
        require(m["origin_node_id"] == p["node_id"], "Snapshot invariant failed")
        require(set(m["target_node_ids"]) == set(p["target_node_ids"]), "Snapshot invariant failed")
        require(abs(m["snap_distance_m"]-p["snap_distance_m"]) < .00001, "Snapshot invariant failed")
    probes = {}
    for pack,coords in {
        "osm-houston-downtown":[(29.76018,-95.36937),(29.748,-95.377),(29.758,-95.365),(29.753,-95.371)],
        "eu-nl-de-be-2024":[(51.5,5.5),(50.0,4.4),(52.000001,6.0),(51.4546,6.7803)],
        "dev-mini":[(29.75,-95.4),(29.76,-95.37)]
    }.items():
        probes[pack]=[snap(graphs[pack],*p) for p in coords]
    out = dict(baseline_sha="f9881b4c6a031ec51d0422aeae129f4c806259c5",
               checked_on=catalog["checked_on"],verified_source_files=len(source_blobs),
               method="Haversine R=6371000; nearest physical endpoint + integer ID tie-break; directed BFS connectivity only",
               live_geocoding="not_verified_transport_unavailable",
               native_route="not_run",agreement="pending_participants_2_and_3",
               graphs={p:{k:v for k,v in g.items() if k not in ("endpoints","adjacency")} for p,g in graphs.items()},
               points=measured,pairs=pairs,probes=probes,eu_controls_reproduced=True)
    if args.check:
        compare_evidence(HERE/"measurements.json", out)
        compare_evidence(HERE/"coverage.geojson", coverage(graphs))
    else:
        args.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
        if args.coverage_output:
            args.coverage_output.write_text(json.dumps(coverage(graphs),indent=2)+"\n", encoding="utf-8")
    print(json.dumps(dict(verified_source_files=len(source_blobs),graphs=out["graphs"],pairs=pairs,
                         snaps={p:round(v["measurement"]["snap_distance_m"],2) for p,v in measured.items()},
                         probes=probes),ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
