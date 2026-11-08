"""Audit representative EU paths and measure the existing native algorithms."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from pathlib import Path

from backend.app.routing import _build_router_graph
from etl.providers.road_graph import load_road_graph_snapshot
from scripts.build_eu_osm_graph import metres

POINTS = {
    "rotterdam": (51.9400, 4.4350),
    "ruhr-duisburg": (51.4546, 6.7803),
    "frankfurt-am-main": (50.128, 8.596),
}


def audit_restrictions(route, edges, relations, states):
    problems = []
    selected = [edges[edge_id] for edge_id in route["edges"]]
    transitions = [
        (
            states[str(edge.from_node)]["incoming_way_id"],
            states[str(edge.from_node)]["osm_node_id"],
            edge.osm_way_id,
            states[str(edge.from_node)]["incoming_from_node"],
            states[str(edge.to_node)]["osm_node_id"],
        )
        for edge in selected
    ]
    way_sequence = [states[str(route["nodes"][0])]["incoming_way_id"]]
    for edge in selected:
        if not way_sequence or way_sequence[-1] != edge.osm_way_id:
            way_sequence.append(edge.osm_way_id)
    for relation in relations:
        tags = relation.get("tags", {})
        restriction = tags.get(
            "restriction:motorcar", tags.get("restriction:motor_vehicle", tags.get("restriction"))
        )
        if not restriction or "motorcar" in tags.get("except", "").split(";"):
            continue
        members = relation.get("members", [])
        sources = [m["ref"] for m in members if m["role"] == "from" and m["type"] == "way"]
        targets = [m["ref"] for m in members if m["role"] == "to" and m["type"] == "way"]
        vias = [m["ref"] for m in members if m["role"] == "via" and m["type"] == "node"]
        via_ways = [m["ref"] for m in members if m["role"] == "via" and m["type"] == "way"]
        for origin, via, target, previous_node, next_node in transitions:
            if origin in sources and via in vias:
                is_target = target in targets
                if restriction == "no_u_turn":
                    is_target = is_target and previous_node == next_node
                if (restriction.startswith("no_") and is_target) or (
                    restriction.startswith("only_") and target not in targets
                ):
                    problems.append({"relation": relation["id"], "restriction": restriction})
        if via_ways:
            for index, way_id in enumerate(way_sequence):
                if way_id not in sources:
                    continue
                following = way_sequence[index + 1 : index + 1 + len(via_ways)]
                after = way_sequence[index + 1 + len(via_ways) : index + 2 + len(via_ways)]
                if restriction.startswith("only_"):
                    for offset, expected_way in enumerate(via_ways):
                        position = index + 1 + offset
                        if position < len(way_sequence) and way_sequence[position] != expected_way:
                            problems.append(
                                {"relation": relation["id"], "restriction": restriction}
                            )
                            break
                        if position >= len(way_sequence):
                            break
                if (
                    following == via_ways
                    and after
                    and (
                        (restriction.startswith("no_") and after[0] in targets)
                        or (restriction.startswith("only_") and after[0] not in targets)
                    )
                ):
                    problems.append({"relation": relation["id"], "restriction": restriction})
    return problems


def largest_component(snapshot):
    adjacency = {node.node_id: [] for node in snapshot.nodes}
    reverse = {node.node_id: [] for node in snapshot.nodes}
    for edge in snapshot.edges:
        adjacency[edge.from_node].append(edge.to_node)
        reverse[edge.to_node].append(edge.from_node)
    seen, order = set(), []
    for start in adjacency:
        if start in seen:
            continue
        stack = [(start, False)]
        while stack:
            node, finishing = stack.pop()
            if finishing:
                order.append(node)
            elif node not in seen:
                seen.add(node)
                stack.append((node, True))
                stack.extend((target, False) for target in adjacency[node] if target not in seen)
    seen, largest = set(), set()
    for start in reversed(order):
        if start in seen:
            continue
        component, stack = set(), [start]
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            component.add(node)
            stack.extend(reverse[node])
        if len(component) > len(largest):
            largest = component
    return largest


def verify_path(route, snapshot, source, target):
    if route["status"] != "ok":
        raise ValueError(f"Unreachable control path: {source} -> {target}: {route['status']}")
    if route["nodes"][0] != source or route["nodes"][-1] != target:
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
    component = largest_component(snapshot)
    candidates = [node for node in snapshot.nodes if node.node_id in component]
    snapped = {}
    for name, point in POINTS.items():
        node = min(candidates, key=lambda n: (metres(point, (n.lat, n.lon)), n.node_id))
        distance = metres(point, (node.lat, node.lon))
        if distance > 2500:
            raise ValueError(f"Endpoint {name} is too far from the retained network: {distance}")
        snapped[name] = {
            "node_id": str(node.node_id),
            "requested_lat_lon": point,
            "node_lat_lon": [node.lat, node.lon],
            "snap_distance_m": distance,
        }
    relations = json.loads(args.manifest.with_name("restrictions.json").read_text(encoding="utf-8"))
    states = json.loads(args.manifest.with_name("turn-states.json").read_text(encoding="utf-8"))
    edge_map = {edge.edge_id: edge for edge in snapshot.edges}
    routes = []
    pairs = [(a, b) for a in POINTS for b in POINTS if a != b]
    for origin, destination in pairs:
        source, target = int(snapped[origin]["node_id"]), int(snapped[destination]["node_id"])
        results = {}
        for algorithm in ("shortest_path", "astar_path"):
            search = getattr(graph, algorithm)
            for _ in range(3):
                search(source, target)
            samples = []
            for _ in range(args.iterations):
                started = time.perf_counter()
                route = search(source, target)
                samples.append((time.perf_counter() - started) * 1000)
                verify_path(route, snapshot, source, target)
            if problems := audit_restrictions(route, edge_map, relations, states):
                raise ValueError(
                    f"Control path {origin}->{destination} violates OSM turn restrictions: "
                    f"{problems}"
                )
            results[algorithm] = {
                "median_ms": statistics.median(samples),
                "p95_ms": sorted(samples)[math.ceil(len(samples) * 0.95) - 1],
                "expanded_nodes": route["expanded_nodes"],
                "distance_m": route["distance_m"],
                "edge_ids": [str(edge_id) for edge_id in route["edges"]],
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
        "endpoint_policy": "nearest state in largest strongly connected component, <=2500m",
        "endpoint_component_nodes": len(component),
        "restriction_relations_audited": len(relations),
        "endpoints": snapped,
        "routes": routes,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {key: value for key, value in report.items() if key not in {"routes", "endpoints"}}
        )
    )


if __name__ == "__main__":
    main()
