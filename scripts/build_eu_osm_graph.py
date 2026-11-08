"""Reproduce the pinned EU motorway POC; no road is invented or snapped together."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict, deque
from pathlib import Path

from scripts.osm_turn_restrictions import via_way_constraints

PACK = "eu-nl-de-be-2024"
POLICY = "osm-motor-vehicle-major-roads-v2"
CLASSES = {"motorway", "motorway_link", "trunk", "trunk_link"}
MAX_BYTES = 100_000_000


def metres(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    value = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 6_371_000 * 2 * math.asin(math.sqrt(min(1.0, max(0.0, value))))


def directions(tags):
    """A static motor-vehicle topology, not an HGV/conditional routing profile."""
    if tags.get("highway") not in CLASSES:
        return ()
    if any(
        key in tags
        for key in (
            "access:conditional",
            "vehicle:conditional",
            "motor_vehicle:conditional",
            "motorcar:conditional",
            "oneway:conditional",
            "oneway:motor_vehicle:conditional",
        )
    ):
        return ()
    access = next(
        (tags[key] for key in ("motorcar", "motor_vehicle", "vehicle", "access") if key in tags),
        "yes",
    )
    if access not in {"yes", "permissive", "designated"}:
        return ()
    value = tags.get("oneway:motor_vehicle", tags.get("oneway"))
    if value is None:
        value = (
            "yes"
            if tags["highway"] in {"motorway", "motorway_link"}
            or tags.get("junction") == "roundabout"
            else "no"
        )
    if value in {"yes", "1", "true"}:
        return (1,)
    if value == "-1":
        return (-1,)
    if value in {"no", "0", "false"}:
        return (1, -1)
    return ()  # Reversible/alternating/unknown direction is not a static road.


def normalize(document):
    if document.get("remark"):
        raise ValueError("Incomplete Overpass response: " + document["remark"])
    objects = {}
    for item in document["elements"]:
        key = (item["type"], int(item["id"]))
        objects[key] = {**objects.get(key, {}), **item}
    coordinates = {}
    for (kind, node_id), item in objects.items():
        if kind != "node":
            continue
        lat, lon = float(item["lat"]), float(item["lon"])
        if not (
            math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180
        ):
            raise ValueError("Invalid OSM coordinate")
        coordinates[node_id] = (lat, lon)
    restrictions = [
        item
        for (kind, _), item in sorted(objects.items())
        if kind == "relation" and item.get("tags", {}).get("type") == "restriction"
    ]
    for relation in restrictions:
        relation["way_nodes"] = {
            str(m["ref"]): objects[("way", m["ref"])]["nodes"]
            for m in relation.get("members", [])
            if m["type"] == "way" and ("way", m["ref"]) in objects
        }
    edges = {}
    omitted = 0
    references = defaultdict(set)
    for (kind, way_id), way in objects.items():
        if kind == "way" and directions(way.get("tags", {})):
            for node_id in way["nodes"]:
                references[node_id].add(way_id)
    protected = {node_id for node_id, ways in references.items() if len(ways) > 1}
    for relation in restrictions:
        members = relation["members"]
        ways = relation["way_nodes"]
        froms = [m["ref"] for m in members if m["role"] == "from" and m["type"] == "way"]
        vias = [m["ref"] for m in members if m["role"] == "via" and m["type"] == "way"]
        tos = [m["ref"] for m in members if m["role"] == "to" and m["type"] == "way"]
        for origin in froms:
            for target in tos:
                chain = [origin, *vias, target]
                for left, right in zip(chain, chain[1:], strict=False):
                    protected.update(set(ways.get(str(left), ())) & set(ways.get(str(right), ())))
    for (kind, _), relation in objects.items():
        if kind == "relation":
            protected.update(
                m["ref"]
                for m in relation.get("members", [])
                if m["type"] == "node" and m["role"] == "via"
            )
    for (kind, way_id), way in sorted(objects.items()):
        if kind != "way":
            continue
        tags = way.get("tags", {})
        orientation = directions(tags)
        if not orientation:
            omitted += 1
            continue
        way_nodes = way["nodes"]
        if any(node_id not in coordinates for node_id in way_nodes):
            raise ValueError("OSM way references a missing node")
        splits = [
            index
            for index, node_id in enumerate(way_nodes)
            if index in {0, len(way_nodes) - 1} or node_id in protected
        ]
        for index, end in zip(splits, splits[1:], strict=False):
            left, right = way_nodes[index], way_nodes[end]
            shape = [coordinates[node_id] for node_id in way_nodes[index : end + 1]]
            if left not in coordinates or right not in coordinates:
                raise ValueError("OSM way references a missing node")
            distance = round(sum(metres(a, b) for a, b in zip(shape, shape[1:], strict=False)), 6)
            if left == right or distance == 0:
                continue
            for direction in orientation:
                source, target = (left, right) if direction == 1 else (right, left)
                identity = f"{way_id}:{index}:{source}:{target}"
                edge_id = int.from_bytes(
                    hashlib.blake2b(identity.encode(), digest_size=8).digest(), "big", signed=True
                )
                if edge_id in edges:
                    raise ValueError("Stable EdgeId collision")
                directed_shape = shape if direction == 1 else list(reversed(shape))
                edges[edge_id] = {
                    "edge_id": edge_id,
                    "from_node": source,
                    "to_node": target,
                    "distance_m": distance,
                    "fixture_risk": 0.0,
                    "osm_way_id": way_id,
                    "road_class": tags["highway"],
                    "geometry": [[p[1], p[0]] for p in directed_shape],
                }
    used = {edge[key] for edge in edges.values() for key in ("from_node", "to_node")}
    nodes = [
        {"node_id": node_id, "lat": coordinates[node_id][0], "lon": coordinates[node_id][1]}
        for node_id in sorted(used)
    ]
    if not nodes or not edges or len(nodes) > 300_000 or len(edges) > 500_000:
        raise ValueError(f"Empty or oversized POC graph: {len(nodes)} nodes, {len(edges)} edges")
    return nodes, sorted(edges.values(), key=lambda edge: edge["edge_id"]), restrictions, omitted


def restriction_kind(relation):
    tags = relation.get("tags", {})
    if set(tags.get("except", "").split(";")) & {"motorcar", "motor_vehicle", "vehicle"}:
        return None
    kind = tags.get(
        "restriction:motorcar", tags.get("restriction:motor_vehicle", tags.get("restriction"))
    )
    if kind is not None and not kind.startswith(("no_", "only_")):
        raise ValueError(f"Unsupported turn restriction: {kind}")
    return kind


def expand_turns(nodes, edges, relations):
    """Compile static OSM turn constraints into an ordinary directed graph.

    A vertex represents an incoming road segment and the relevant physical-edge
    suffix, or a neutral coordinate start. Each arc traverses one real segment; its distance
    and geometry remain physical. No zero-length connectors or Python path search.
    """
    adjacency = defaultdict(list)
    by_id = {edge["edge_id"]: edge for edge in edges}
    for edge in edges:
        adjacency[edge["from_node"]].append(edge)
    node_rules = defaultdict(list)
    for relation in relations:
        kind = restriction_kind(relation)
        if kind is None:
            continue
        members = relation["members"]
        origins = [m["ref"] for m in members if m["type"] == "way" and m["role"] == "from"]
        targets = {m["ref"] for m in members if m["type"] == "way" and m["role"] == "to"}
        via_nodes = [m["ref"] for m in members if m["type"] == "node" and m["role"] == "via"]
        for origin in origins:
            if len(via_nodes) == 1:
                node_rules[via_nodes[0]].append((origin, targets, kind))
    constraints = via_way_constraints(edges, relations, restriction_kind)
    prefixes = {
        prefix[:length] for prefix, _, _ in constraints for length in range(1, len(prefix) + 1)
    }
    prefixes_by_last = defaultdict(list)
    for prefix in prefixes:
        prefixes_by_last[prefix[-1]].append(prefix)
    for candidates in prefixes_by_last.values():
        candidates.sort(key=len, reverse=True)

    def suffix(history, edge_id):
        expanded = (*history, edge_id)
        return next(
            (prefix for prefix in prefixes_by_last[edge_id] if expanded[-len(prefix) :] == prefix),
            (),
        )

    pattern_rules = defaultdict(list)
    for prefix, targets, kind in constraints:
        pattern_rules[prefix].append((targets, kind))
    active_rules = {
        history: [
            rule
            for prefix, rules in pattern_rules.items()
            if len(prefix) <= len(history) and history[-len(prefix) :] == prefix
            for rule in rules
        ]
        for history in prefixes
    }
    states = {}
    state_ids = set()
    queue = deque()

    def state_for(edge, history):
        key = (edge["edge_id"], history)
        if key not in states:
            encoded = json.dumps(key, separators=(",", ":")).encode()
            state_id = int.from_bytes(
                hashlib.blake2b(encoded, digest_size=8).digest(), "big", signed=True
            )
            if state_id in state_ids:
                raise ValueError("Turn-state NodeId collision")
            state_ids.add(state_id)
            states[key] = state_id
            queue.append(key)
        return states[key]

    for edge in edges:
        state_for(edge, suffix((), edge["edge_id"]))
    expanded_edges = {}
    while queue:
        previous_id, history = queue.popleft()
        previous = by_id[previous_id]
        state_id = states[(previous_id, history)]
        for edge in adjacency[previous["to_node"]]:
            forbidden = False
            for origin, targets, kind in node_rules[previous["to_node"]]:
                if origin != previous["osm_way_id"]:
                    continue
                is_target = edge["osm_way_id"] in targets
                if kind in {"no_u_turn", "only_u_turn"}:
                    is_target = is_target and edge["to_node"] == previous["from_node"]
                if (kind.startswith("no_") and is_target) or (
                    kind.startswith("only_") and not is_target
                ):
                    forbidden = True
            for targets, kind in active_rules.get(history, ()):
                if (kind == "no" and edge["edge_id"] in targets) or (
                    kind == "only" and edge["edge_id"] not in targets
                ):
                    forbidden = True
            if forbidden:
                continue
            next_history = suffix(history, edge["edge_id"])
            target_id = state_for(edge, next_history)
            identity = f"{state_id}:{edge['edge_id']}:{target_id}".encode()
            edge_id = int.from_bytes(
                hashlib.blake2b(identity, digest_size=8).digest(), "big", signed=True
            )
            if edge_id in expanded_edges:
                raise ValueError("Turn-edge EdgeId collision")
            expanded_edges[edge_id] = {
                **edge,
                "edge_id": edge_id,
                "from_node": state_id,
                "to_node": target_id,
            }
        if len(states) > 300_000 or len(expanded_edges) > 750_000:
            raise ValueError("Turn-expanded POC exceeds budget")
    coordinates = {node["node_id"]: node for node in nodes}
    state_map = {
        str(state_id): {
            "osm_node_id": by_id[edge_id]["to_node"],
            "incoming_from_node": by_id[edge_id]["from_node"],
            "incoming_way_id": by_id[edge_id]["osm_way_id"],
            "incoming_edge_id": edge_id,
            "kind": "arrival",
            "history": history,
        }
        for (edge_id, history), state_id in states.items()
    }
    expanded_nodes = [
        {
            "node_id": state_id,
            "lat": coordinates[by_id[edge_id]["to_node"]]["lat"],
            "lon": coordinates[by_id[edge_id]["to_node"]]["lon"],
        }
        for (edge_id, _), state_id in states.items()
    ]
    # A coordinate origin has no previously traversed road or turn restriction.
    # These arcs consume a real first segment, with its physical length/geometry.
    for node in nodes:
        state_id = int.from_bytes(
            hashlib.blake2b(f"start:{node['node_id']}".encode(), digest_size=8).digest(),
            "big",
            signed=True,
        )
        if state_id in state_ids:
            raise ValueError("Start-state NodeId collision")
        state_ids.add(state_id)
        expanded_nodes.append({**node, "node_id": state_id})
        state_map[str(state_id)] = {
            "osm_node_id": node["node_id"],
            "kind": "start",
            "incoming_way_id": None,
            "incoming_from_node": None,
            "incoming_edge_id": None,
            "history": (),
        }
        for edge in adjacency[node["node_id"]]:
            target_id = states[(edge["edge_id"], suffix((), edge["edge_id"]))]
            edge_id = int.from_bytes(
                hashlib.blake2b(
                    f"{state_id}:{edge['edge_id']}:{target_id}".encode(), digest_size=8
                ).digest(),
                "big",
                signed=True,
            )
            if edge_id in expanded_edges:
                raise ValueError("Start-edge EdgeId collision")
            expanded_edges[edge_id] = {
                **edge,
                "edge_id": edge_id,
                "from_node": state_id,
                "to_node": target_id,
            }
    return (
        sorted(expanded_nodes, key=lambda n: n["node_id"]),
        sorted(expanded_edges.values(), key=lambda e: e["edge_id"]),
        state_map,
    )


def write_graph(output, nodes, edges, source, *, sample=False, states=None, restrictions=None):
    output.mkdir(parents=True, exist_ok=True)
    for filename, rows in (("road_nodes.csv", nodes), ("road_edges.csv", edges)):
        with (output / filename).open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        **row,
                        **(
                            {"geometry": json.dumps(row["geometry"], separators=(",", ":"))}
                            if "geometry" in row
                            else {}
                        ),
                    }
                )
    label = "sample" if sample else "corridor"
    version = f"eu-osm-{label}-20261108-{source['sha256'][:12]}-v2"
    release = 2026110804 if sample else 2026110803
    import yaml

    manifest = {
        "name": PACK,
        "version": 1,
        "network_release_id": release,
        "type": "real",
        "graph_version": version,
        "turn_state_file": "turn-states.json" if states is not None else None,
        "spatial_scope": "NL-DE major-road POC bbox 49.9,4.3,52.0,8.9"
        + ("; small offline subset" if sample else ""),
        "temporal_scope": "OSM snapshot " + source["osm_timestamp"],
        "sources": [
            {
                "id": "openstreetmap-overpass-eu-major-roads",
                "upstream_version": source["osm_timestamp"],
                "url": source["url"],
                "sha256": source["sha256"],
                "file_size": source["file_size"],
            }
        ],
        "notes": (
            f"{POLICY}; static major-road topology, "
            "not HGV navigation or a validated EU risk model. "
            "Base risk 0 is an unavailable-model placeholder, not an estimated probability."
        ),
    }
    (output / "manifest.yaml").write_text(
        yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8", newline="\n"
    )
    sidecars = {}
    if states is not None:
        sidecars["turn-states.json"] = states
    if restrictions is not None:
        sidecars["restrictions.json"] = restrictions
    for name, content in sidecars.items():
        (output / name).write_text(
            json.dumps(content, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
    hashes = {
        name: hashlib.sha256((output / name).read_bytes()).hexdigest()
        for name in ("manifest.yaml", "road_nodes.csv", "road_edges.csv", *sidecars)
    }
    (output / "graph-files.json").write_text(
        json.dumps(
            {
                "policy_version": POLICY,
                "graph_version": version,
                "sha256": hashes,
                "node_count": len(nodes),
                "edge_count": len(edges),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(args.source.read_text(encoding="utf-8"))
    if args.input.stat().st_size > MAX_BYTES:
        raise ValueError("OSM input exceeds budget")
    raw = args.input.read_bytes()
    if len(raw) != source["file_size"] or hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("OSM source bytes do not match the pinned release")
    nodes, edges, restrictions, omitted = normalize(json.loads(raw))
    nodes, edges, states = expand_turns(nodes, edges, restrictions)
    version = write_graph(
        args.output, nodes, edges, source, states=states, restrictions=restrictions
    )
    print(
        json.dumps(
            {
                "graph_version": version,
                "nodes": len(nodes),
                "edges": len(edges),
                "restrictions": len(restrictions),
                "omitted_ways": omitted,
            }
        )
    )


if __name__ == "__main__":
    main()
