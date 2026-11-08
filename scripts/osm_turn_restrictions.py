"""Compile via-way relations to physical directed edge prefixes, offline only."""

from collections import defaultdict


def via_way_constraints(edges, relations, kind_for):
    by_way = defaultdict(list)
    by_way_nodes = defaultdict(set)
    for edge in edges:
        by_way[edge["osm_way_id"]].append(edge)
        by_way_nodes[edge["osm_way_id"]].update((edge["from_node"], edge["to_node"]))
    constraints = []
    for relation in relations:
        kind = kind_for(relation)
        members = relation.get("members", [])
        vias = [m["ref"] for m in members if m["type"] == "way" and m["role"] == "via"]
        if not kind or not vias:
            continue
        origins = [m["ref"] for m in members if m["type"] == "way" and m["role"] == "from"]
        targets = [m["ref"] for m in members if m["type"] == "way" and m["role"] == "to"]
        raw_nodes = relation.get("way_nodes", {})

        def junctions(left, right, raw_nodes=raw_nodes):
            return set(raw_nodes.get(str(left), by_way_nodes[left])) & set(
                raw_nodes.get(str(right), by_way_nodes[right])
            )

        # The first-goal traversal is defined only for unambiguous boundaries.
        # Validate the whole relation before producing any partial constraints.
        boundaries = [(origin, [vias[0]]) for origin in origins] + [
            (way, [vias[index + 1]] if index + 1 < len(vias) else targets)
            for index, way in enumerate(vias)
        ]
        for way, following in boundaries:
            if len(set().union(*(junctions(way, other) for other in following))) > 1:
                raise ValueError(
                    f"Ambiguous via-way relation {relation['id']}: multiple junctions "
                    f"between way {way} and {following}"
                )

        def paths(way, start, goals):
            adjacency = defaultdict(list)
            for edge in by_way[way]:
                adjacency[edge["from_node"]].append(edge)
            stack = [(start, (), frozenset({start}))]
            visited = 0
            while stack:
                visited += 1
                if visited > 5000:
                    raise ValueError("Via-way restriction exceeds search budget")
                node, path, seen = stack.pop()
                if path and node in goals:
                    yield path, node
                    continue
                if len(path) > 1000:
                    raise ValueError("Via-way restriction exceeds path budget")
                for edge in adjacency[node]:
                    if edge["to_node"] == start and path and start in goals:
                        yield (*path, edge["edge_id"]), start
                        continue
                    if edge["to_node"] not in seen:
                        stack.append(
                            (edge["to_node"], (*path, edge["edge_id"]), seen | {edge["to_node"]})
                        )

        # Group all alternatives belonging to the same relation and exact prefix.
        only = defaultdict(set)
        no = defaultdict(set)

        def publish(prefix, following, kind=kind, only=only, no=no):
            if kind.startswith("only_"):
                for length in range(1, len(prefix)):
                    only[prefix[:length]].add(prefix[length])
                only[prefix].update(following)
            else:
                no[prefix].update(following)

        def walk(prefix, node, index, vias=vias, targets=targets, kind=kind):
            if index == len(vias):
                following = {
                    e["edge_id"]
                    for target in targets
                    for e in by_way[target]
                    if e["from_node"] == node
                }
                publish(prefix, following)
                return
            way = vias[index]
            next_ways = [vias[index + 1]] if index + 1 < len(vias) else targets
            goals = set().union(*(junctions(way, other) for other in next_ways))
            found = False
            for path, end in paths(way, node, goals):
                found = True
                walk((*prefix, *path), end, index + 1)
            if not found and kind.startswith("only_"):
                # The mandatory continuation leaves the retained road profile.
                publish(prefix, set())

        for origin in origins:
            entries = junctions(origin, vias[0])
            for edge in by_way[origin]:
                if edge["to_node"] in entries:
                    walk((edge["edge_id"],), edge["to_node"], 0)
        constraints.extend((prefix, following, "only") for prefix, following in only.items())
        constraints.extend((prefix, following, "no") for prefix, following in no.items())
    return constraints
