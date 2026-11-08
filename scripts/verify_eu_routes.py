"""Audit coordinate endpoints and measure the existing native algorithms."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from pathlib import Path

from backend.app.routing import _build_router_graph, nearest_endpoint
from backend.app.schemas import Coordinate
from etl.providers.road_graph import load_road_graph_snapshot
from scripts.audit_eu_turns import audit_restrictions
from scripts.build_eu_osm_graph import metres

POINTS = {
    "rotterdam": (51.9400, 4.4350),
    "ruhr-duisburg": (51.4546, 6.7803),
    "frankfurt-am-main": (50.1284144, 8.5905859),
}


def verify_path(route, snapshot, source, target):
    if route["status"] != "ok":
        raise ValueError(f"Unreachable control path: {source} -> {target}: {route['status']}")
    targets = target if isinstance(target, (tuple, list)) else (target,)
    if route["nodes"][0] != source or route["nodes"][-1] not in targets:
        raise ValueError("Native endpoints mismatch")
    edges = {e.edge_id: e for e in snapshot.edges}
    chain = [edges[edge_id] for edge_id in route["edges"]]
    for index, edge in enumerate(chain):
        if (edge.from_node, edge.to_node) != tuple(route["nodes"][index : index + 2]):
            raise ValueError("Directed edge chain mismatch")
        if index and chain[index - 1].geometry[-1] != edge.geometry[0]:
            raise ValueError("Disconnected route geometry")
    if not math.isclose(sum(e.distance_m for e in chain), route["distance_m"], rel_tol=1e-10):
        raise ValueError("Native distance differs from physical edge sum")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.iterations <= 1000:
        parser.error("iterations must be in [1,1000]")
    started = time.perf_counter()
    snapshot = load_road_graph_snapshot(args.manifest)
    graph = _build_router_graph(snapshot)
    load_ms = (time.perf_counter() - started) * 1000
    snapped = {}
    for name, point in POINTS.items():
        endpoint = nearest_endpoint(snapshot, Coordinate(lat=point[0], lon=point[1]))
        node = endpoint.start_node
        distance = metres(point, (node.lat, node.lon))
        if distance > 2500:
            raise ValueError(f"Endpoint {name} is too far from the retained network: {distance}")
        snapped[name] = {
            "node_id": str(node.node_id),
            "physical_node_id": str(endpoint.physical_node_id),
            "target_node_ids": [str(n) for n in endpoint.arrival_node_ids],
            "requested_lat_lon": point,
            "node_lat_lon": [node.lat, node.lon],
            "snap_distance_m": distance,
        }
    relations = json.loads(args.manifest.with_name("restrictions.json").read_text(encoding="utf-8"))
    states = json.loads(args.manifest.with_name("turn-states.json").read_text(encoding="utf-8"))
    edge_map = {edge.edge_id: edge for edge in snapshot.edges}
    routes = []
    for origin, destination in ((a, b) for a in POINTS for b in POINTS if a != b):
        source = int(snapped[origin]["node_id"])
        targets = [int(n) for n in snapped[destination]["target_node_ids"]]
        results = {}
        for algorithm in ("shortest_path", "astar_path"):
            search = getattr(graph, algorithm + "_to_any")
            for _ in range(3):
                search(source, targets)
            samples = []
            for _ in range(args.iterations):
                started = time.perf_counter()
                route = search(source, targets)
                samples.append((time.perf_counter() - started) * 1000)
                verify_path(route, snapshot, source, targets)
            if problems := audit_restrictions(route, edge_map, relations, states):
                raise ValueError(
                    f"Control path {origin}->{destination} violates restrictions: {problems}"
                )
            results[algorithm] = {
                "median_ms": statistics.median(samples),
                "p95_ms": sorted(samples)[math.ceil(len(samples) * 0.95) - 1],
                "expanded_nodes": route["expanded_nodes"],
                "distance_m": route["distance_m"],
                "edge_ids": [str(e) for e in route["edges"]],
            }
        if not math.isclose(
            results["shortest_path"]["distance_m"],
            results["astar_path"]["distance_m"],
            rel_tol=1e-10,
        ):
            raise ValueError("Dijkstra and A* disagree")
        routes.append({"origin": origin, "destination": destination, **results})
    report = {
        "data_pack": snapshot.data_pack_id,
        "graph_version": snapshot.graph_version,
        "network_release_id": snapshot.network_release_id,
        "node_count": snapshot.node_count,
        "edge_count": snapshot.edge_count,
        "load_and_build_ms": load_ms,
        "iterations": args.iterations,
        "warmup": 3,
        "timing_scope": "pybind call plus native search; validation excluded",
        "endpoint_policy": "nearest physical OSM node; neutral start / all arrival states; <=2500m",
        "restriction_relations_audited": len(relations),
        "endpoints": snapped,
        "routes": routes,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in {"routes", "endpoints"}}))


if __name__ == "__main__":
    main()
