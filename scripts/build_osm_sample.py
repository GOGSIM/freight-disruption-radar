"""Build the committed Houston OSM routing sample from an Overpass JSON response.

The input is the unmodified result of the query documented in the generated
manifest.  Only routable road segments whose endpoints are inside the bbox are
kept, then the largest connected component is exported deterministically.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import json
import math
from collections import defaultdict, deque
from pathlib import Path

BBOX = (29.748, -95.377, 29.758, -95.365)
ALLOWED_HIGHWAYS = {
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "tertiary",
    "tertiary_link",
    "unclassified",
    "residential",
    "living_street",
    "service",
}
RISK_BY_CLASS = {
    "motorway": 0.10,
    "motorway_link": 0.12,
    "trunk": 0.13,
    "trunk_link": 0.15,
    "primary": 0.18,
    "primary_link": 0.20,
    "secondary": 0.22,
    "secondary_link": 0.24,
    "tertiary": 0.26,
    "tertiary_link": 0.28,
    "unclassified": 0.30,
    "residential": 0.32,
    "living_street": 0.34,
    "service": 0.36,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    document = json.loads(args.input.read_text(encoding="utf-8"))
    elements = document["elements"]
    nodes = {
        int(item["id"]): (float(item["lat"]), float(item["lon"]))
        for item in elements
        if item.get("type") == "node"
    }
    ways = [item for item in elements if item.get("type") == "way"]
    edges: list[dict[str, object]] = []

    for way in ways:
        tags = way.get("tags", {})
        road_class = tags.get("highway")
        if road_class not in ALLOWED_HIGHWAYS:
            continue
        way_nodes = [int(value) for value in way.get("nodes", [])]
        oneway = str(tags.get("oneway", "")).lower()
        forward = oneway != "-1"
        reverse = oneway not in {"yes", "1", "true", "-1"} and tags.get("junction") != "roundabout"
        if oneway == "-1":
            reverse = True
        for index, (left, right) in enumerate(zip(way_nodes, way_nodes[1:], strict=False)):
            if left not in nodes or right not in nodes:
                continue
            if not (_inside(nodes[left]) and _inside(nodes[right])):
                continue
            distance = round(_haversine(nodes[left], nodes[right]), 3)
            base = int(way["id"]) * 10_000 + index * 2
            if forward:
                edges.append(_edge(base, way, road_class, left, right, nodes, distance))
            if reverse:
                edges.append(_edge(base + 1, way, road_class, right, left, nodes, distance))

    component = _largest_component(edges, limit=350)
    edges = [
        edge
        for edge in edges
        if edge["from_node"] in component and edge["to_node"] in component
    ]
    used_nodes = {int(edge["from_node"]) for edge in edges} | {
        int(edge["to_node"]) for edge in edges
    }
    selected_way_ids = {int(edge["osm_way_id"]) for edge in edges}

    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    _write_csv(
        output / "road_nodes.csv",
        ["node_id", "lat", "lon"],
        ({"node_id": node_id, "lat": nodes[node_id][0], "lon": nodes[node_id][1]}
         for node_id in sorted(used_nodes)),
    )
    _write_csv(
        output / "road_edges.csv",
        [
            "edge_id",
            "from_node",
            "to_node",
            "distance_m",
            "fixture_risk",
            "osm_way_id",
            "road_class",
            "geometry",
        ],
        (edge for edge in sorted(edges, key=lambda item: int(item["edge_id"]))),
    )

    extract_elements = []
    for item in elements:
        if item.get("type") == "node" and int(item["id"]) in used_nodes:
            extract_elements.append(item)
        elif item.get("type") == "way" and int(item["id"]) in selected_way_ids:
            clipped = dict(item)
            clipped["nodes"] = [
                value for value in item.get("nodes", []) if int(value) in used_nodes
            ]
            extract_elements.append(clipped)
    extract = {
        "version": 0.6,
        "generator": document.get("generator"),
        "osm3s": document.get("osm3s"),
        "elements": extract_elements,
    }
    extract_text = json.dumps(extract, indent=2, sort_keys=True) + "\n"
    extract_bytes = extract_text.encode("utf-8")
    (output / "osm-extract.json").write_bytes(extract_bytes)
    digest = hashlib.sha256(extract_bytes).hexdigest()
    route = _representative_route(edges, used_nodes)
    (output / "expected-route.json").write_text(
        json.dumps(route, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    timestamp = document.get("osm3s", {}).get("timestamp_osm_base", "2026-10-12T07:58:33Z")
    manifest = f'''name: osm-houston-downtown
version: 1
network_release_id: 2026101201
type: real
graph_version: osm-houston-downtown-20261012
spatial_scope: "Downtown Houston bbox 29.748,-95.377,29.758,-95.365"
temporal_scope: "OSM snapshot {timestamp}"
sources:
  - id: openstreetmap-overpass
    upstream_version: "{timestamp}"
    url: "https://overpass-api.de/api/interpreter"
    sha256: {digest}
    file_size: {len(extract_bytes)}
notes: "Real OpenStreetMap road topology; ODbL attribution is documented in README.md."
'''
    (output / "manifest.yaml").write_text(manifest, encoding="utf-8")
    print(
        f"OSM sample built: nodes={len(used_nodes)} edges={len(edges)} "
        f"route_edges={len(route['edge_ids'])}"
    )
    return 0


def _inside(point: tuple[float, float]) -> bool:
    south, west, north, east = BBOX
    lat, lon = point
    return south <= lat <= north and west <= lon <= east


def _edge(
    edge_id: int,
    way: dict[str, object],
    road_class: str,
    source: int,
    target: int,
    nodes: dict[int, tuple[float, float]],
    distance: float,
) -> dict[str, object]:
    source_lat, source_lon = nodes[source]
    target_lat, target_lon = nodes[target]
    return {
        "edge_id": edge_id,
        "from_node": source,
        "to_node": target,
        "distance_m": distance,
        "fixture_risk": RISK_BY_CLASS[road_class],
        "osm_way_id": int(way["id"]),
        "road_class": road_class,
        "geometry": json.dumps(
            [[source_lon, source_lat], [target_lon, target_lat]], separators=(",", ":")
        ),
    }


def _largest_component(edges: list[dict[str, object]], *, limit: int) -> set[int]:
    neighbors: dict[int, set[int]] = defaultdict(set)
    for edge in edges:
        source = int(edge["from_node"])
        target = int(edge["to_node"])
        neighbors[source].add(target)
        neighbors[target].add(source)
    remaining = set(neighbors)
    components: list[set[int]] = []
    while remaining:
        root = min(remaining)
        component = {root}
        queue = deque([root])
        remaining.remove(root)
        while queue:
            current = queue.popleft()
            for neighbor in neighbors[current]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    queue.append(neighbor)
        components.append(component)
    largest = max(components, key=lambda item: (len(item), -min(item)))
    if len(largest) <= limit:
        return largest
    root = max(largest, key=lambda node: (len(neighbors[node]), -node))
    selected = {root}
    queue = deque([root])
    while queue and len(selected) < limit:
        current = queue.popleft()
        for neighbor in sorted(neighbors[current]):
            if neighbor in largest and neighbor not in selected:
                selected.add(neighbor)
                queue.append(neighbor)
                if len(selected) == limit:
                    break
    return selected


def _representative_route(
    edges: list[dict[str, object]], nodes: set[int]
) -> dict[str, object]:
    adjacency: dict[int, list[tuple[int, float, int]]] = defaultdict(list)
    for edge in edges:
        adjacency[int(edge["from_node"])].append(
            (int(edge["to_node"]), float(edge["distance_m"]), int(edge["edge_id"]))
        )
    candidates = sorted(nodes)
    step = max(1, len(candidates) // 50)
    sampled = candidates[::step]
    best: tuple[float, int, int, list[int]] | None = None
    for source in sampled:
        distances = {source: 0.0}
        previous: dict[int, tuple[int, int]] = {}
        queue = [(0.0, source)]
        while queue:
            distance, current = heapq.heappop(queue)
            if distance != distances[current]:
                continue
            for target, weight, edge_id in adjacency[current]:
                candidate = distance + weight
                if candidate < distances.get(target, math.inf):
                    distances[target] = candidate
                    previous[target] = (current, edge_id)
                    heapq.heappush(queue, (candidate, target))
        for target in sampled:
            distance = distances.get(target)
            if distance is None or target == source:
                continue
            route_edges: list[int] = []
            cursor = target
            while cursor != source:
                cursor, edge_id = previous[cursor]
                route_edges.append(edge_id)
            route_edges.reverse()
            candidate_route = (distance, source, target, route_edges)
            if best is None or candidate_route[0] > best[0]:
                best = candidate_route
    if best is None:
        raise RuntimeError("OSM sample does not contain a reachable route")
    distance, source, target, route_edges = best
    return {
        "data_pack": "osm-houston-downtown",
        "origin_node_id": str(source),
        "destination_node_id": str(target),
        "edge_ids": [str(value) for value in route_edges],
        "distance_m": round(distance, 3),
    }


def _haversine(left: tuple[float, float], right: tuple[float, float]) -> float:
    radius = 6_371_000.0
    lat_a, lon_a = map(math.radians, left)
    lat_b, lon_b = map(math.radians, right)
    d_lat = lat_b - lat_a
    d_lon = lon_b - lon_a
    value = math.sin(d_lat / 2) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(d_lon / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def _write_csv(path: Path, fields: list[str], rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    raise SystemExit(main())
