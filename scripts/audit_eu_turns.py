"""Independent route audit against relation member geometry, not compiled prefixes."""

from collections import defaultdict


def audit_restrictions(route, edges, relations, states):
    if not route.get("nodes"):
        return []
    first = states[str(route["nodes"][0])]
    segments = (
        []
        if first["kind"] == "start"
        else [(first["incoming_way_id"], first["incoming_from_node"], first["osm_node_id"])]
    )
    segments += [
        (
            edges[e].osm_way_id,
            states[str(edges[e].from_node)]["osm_node_id"],
            states[str(edges[e].to_node)]["osm_node_id"],
        )
        for e in route["edges"]
    ]
    by_way = defaultdict(list)
    for index, segment in enumerate(segments):
        by_way[segment[0]].append(index)
    problems = []
    for relation in relations:
        tags = relation.get("tags", {})
        kind = tags.get(
            "restriction:motorcar", tags.get("restriction:motor_vehicle", tags.get("restriction"))
        )
        if not kind or set(tags.get("except", "").split(";")) & {
            "motorcar",
            "motor_vehicle",
            "vehicle",
        }:
            continue
        members = relation.get("members", [])
        origins = [m["ref"] for m in members if m["type"] == "way" and m["role"] == "from"]
        targets = [m["ref"] for m in members if m["type"] == "way" and m["role"] == "to"]
        via_nodes = [m["ref"] for m in members if m["type"] == "node" and m["role"] == "via"]
        vias = [m["ref"] for m in members if m["type"] == "way" and m["role"] == "via"]
        raw_nodes = relation.get("way_nodes", {})

        def junctions(left, right, raw_nodes=raw_nodes):
            return set(raw_nodes.get(str(left), ())) & set(raw_nodes.get(str(right), ()))

        if vias:
            # Independently reject ambiguous member geometry, even if the route
            # stops before the first exit. Never report such a relation as audited.
            pairs = [(origin, [vias[0]]) for origin in origins]
            pairs += [
                (via, [vias[i + 1]] if i + 1 < len(vias) else targets) for i, via in enumerate(vias)
            ]
            for left, rights in pairs:
                shared = {node for right in rights for node in junctions(left, right)}
                if len(shared) > 1:
                    raise ValueError(
                        f"Ambiguous via-way relation {relation['id']}: multiple junctions "
                        f"between way {left} and {rights}"
                    )

        def bad(relation=relation, kind=kind):
            problems.append({"relation": relation["id"], "restriction": kind})

        for origin in origins:
            for index in by_way[origin]:
                if index + 1 == len(segments):
                    continue  # Stopping at a junction does not invent a next turn.
                before, after = segments[index], segments[index + 1]
                if via_nodes and before[2] in via_nodes:
                    is_target = after[0] in targets
                    if kind in {"no_u_turn", "only_u_turn"}:
                        is_target = is_target and before[1] == after[2]
                    if (kind.startswith("no_") and is_target) or (
                        kind.startswith("only_") and not is_target
                    ):
                        bad()
                if not vias or before[2] not in junctions(origin, vias[0]):
                    continue
                if after[0] != vias[0]:
                    if kind.startswith("only_"):
                        bad()
                    continue
                stage = 0
                for position in range(index + 2, len(segments)):
                    previous, following = segments[position - 1], segments[position]
                    expected = [vias[stage + 1]] if stage + 1 < len(vias) else targets
                    boundary = set().union(*(junctions(vias[stage], w) for w in expected))
                    if previous[2] in boundary:
                        if following[0] in expected:
                            stage += 1
                            if stage == len(vias):
                                if kind.startswith("no_"):
                                    bad()
                                break
                        else:
                            if kind.startswith("only_"):
                                bad()
                            break
                    elif following[0] != vias[stage]:
                        if kind.startswith("only_"):
                            bad()
                        break
    return problems
