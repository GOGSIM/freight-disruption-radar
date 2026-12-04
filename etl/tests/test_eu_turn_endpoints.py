from __future__ import annotations

import importlib.util

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.routing import RouterRegistry, _build_router_graph
from etl.providers.road_graph import load_road_graph_snapshot
from scripts.build_eu_osm_graph import expand_turns, write_graph


def graph_parts(spec):
    ids = sorted({n for _, a, b, _ in spec for n in (a, b)})
    nodes = [{"node_id": i, "lat": 51, "lon": 5 + i / 100} for i in ids]
    edges = [
        {
            "edge_id": i,
            "from_node": a,
            "to_node": b,
            "osm_way_id": way,
            "geometry": [[5 + a / 100, 51], [5 + b / 100, 51]],
            "distance_m": 10,
            "fixture_risk": 0,
            "road_class": "trunk",
        }
        for i, a, b, way in spec
    ]
    return nodes, edges


def relation(kind, *, via=20):
    return {
        "id": 100,
        "tags": {"restriction": kind},
        "members": [
            {"type": "way", "ref": 10, "role": "from"},
            {"type": "way", "ref": via, "role": "via"},
            {"type": "way", "ref": 30, "role": "to"},
        ],
    }


def test_only_way_rule_is_local_and_also_blocks_same_way_bypass():
    nodes, edges = graph_parts(
        [
            (1, 0, 1, 10),
            (2, 1, 2, 10),
            (3, 1, 6, 99),
            (4, 2, 3, 20),
            (5, 3, 4, 30),
            (6, 2, 7, 10),
            (7, 3, 8, 20),
        ]
    )
    _, expanded, states = expand_turns(nodes, edges, [relation("only_straight_on")])

    def outgoing(physical, incoming):
        return {
            e["osm_way_id"]
            for e in expanded
            if states[str(e["from_node"])]["osm_node_id"] == physical
            and states[str(e["from_node"])]["incoming_way_id"] == incoming
        }

    assert 99 in outgoing(1, 10)  # An earlier junction on the same from-way is unrestricted.
    assert outgoing(2, 10) == {20}  # Continuing A past the actual entry is forbidden.
    active = {int(k) for k, s in states.items() if s["osm_node_id"] == 3 and s["history"]}
    assert active
    assert {e["osm_way_id"] for e in expanded if e["from_node"] in active} == {30}


@pytest.mark.parametrize("kind", ["no_straight_on", "only_straight_on"])
def test_via_way_chain_remembers_exact_segments_and_preserves_other_approaches(kind):
    nodes, edges = graph_parts(
        [(1, 0, 1, 10), (2, 1, 2, 20), (3, 2, 3, 20), (4, 3, 4, 30), (5, 5, 2, 99), (6, 3, 6, 80)]
    )
    _, expanded, states = expand_turns(nodes, edges, [relation(kind)])
    active = {int(k) for k, s in states.items() if tuple(s["history"]) == (1, 2, 3)}
    assert active
    exits = {e["osm_way_id"] for e in expanded if e["from_node"] in active}
    assert exits == ({80} if kind.startswith("no_") else {30})
    ordinary = {
        int(k)
        for k, s in states.items()
        if s["osm_node_id"] == 3 and s["kind"] == "arrival" and not s["history"]
    }
    assert any(e["from_node"] in ordinary and e["osm_way_id"] == 30 for e in expanded)
    assert expand_turns(nodes, list(reversed(edges)), [relation(kind)]) == expand_turns(
        nodes, edges, [relation(kind)]
    )


@pytest.mark.skipif(importlib.util.find_spec("freight_router_py") is None, reason="native required")
def test_coordinate_endpoints_have_no_invented_incoming_manoeuvre(tmp_path, monkeypatch):
    nodes, edges = graph_parts([(1, 0, 1, 10), (2, 1, 2, 30), (3, 3, 1, 80), (4, 2, 4, 90)])
    rule = {
        "id": 8,
        "tags": {"restriction": "no_right_turn"},
        "members": [
            {"type": "way", "ref": 10, "role": "from"},
            {"type": "node", "ref": 1, "role": "via"},
            {"type": "way", "ref": 30, "role": "to"},
        ],
    }
    nodes, edges, states = expand_turns(nodes, edges, [rule])
    source = {
        "sha256": "0" * 64,
        "file_size": 1,
        "url": "https://example.org/source",
        "osm_timestamp": "2026-11-08T11:08:07Z",
    }
    write_graph(tmp_path, nodes, edges, source, states=states, restrictions=[rule])
    snapshot = load_road_graph_snapshot(tmp_path / "manifest.yaml")
    graph = _build_router_graph(snapshot)
    registry = RouterRegistry.from_data_packs({snapshot.data_pack_id: tmp_path / "manifest.yaml"})
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "file")
    from backend.app.endpoint_policy import EndpointPolicy

    policy = EndpointPolicy(data_pack=snapshot.data_pack_id, graph_version=snapshot.graph_version,
                            network_release_id=str(snapshot.network_release_id), version="test-turn-snap-v1",
                            bbox=(4,50,6,52), max_snap_distance_m=10)
    app = create_app(router_registry=registry, endpoint_policies={snapshot.data_pack_id:policy})
    with TestClient(app) as client:

        def request(a, b):
            return client.post(
                "/api/v1/routes/compare",
                json={
                    "data_pack": snapshot.data_pack_id,
                    "origin": {"lat": 51, "lon": 5 + a / 100},
                    "destination": {"lat": 51, "lon": 5 + b / 100},
                },
            )

        # A true approach on A is prohibited; a trip starting at the junction is free.
        assert request(0, 2).status_code == 404
        assert request(1, 2).json()["shortest"]["distance_m"] == 10
        assert request(3, 2).json()["shortest"]["distance_m"] == 20
        for origin in (0, 3):
            route = request(origin, 1)
            assert route.status_code == 200, route.text
            assert route.json()["shortest"]["distance_m"] == 10
        assert request(1, 1).json()["shortest"]["geometry"] is None
        endpoint = next(e for e in snapshot.coordinate_endpoints if e.physical_node_id == 1)
        start = next(e for e in snapshot.coordinate_endpoints if e.physical_node_id == 0)
        dijkstra = graph.shortest_path_to_any(start.start_node.node_id, endpoint.arrival_node_ids)
        astar = graph.astar_path_to_any(start.start_node.node_id, endpoint.arrival_node_ids)
        assert astar["distance_m"] == dijkstra["distance_m"] == 10


@pytest.mark.skipif(importlib.util.find_spec("freight_router_py") is None, reason="native required")
def test_native_target_sets_validate_ids_and_keep_scalar_contract():
    import freight_router_py as native

    graph = native.RouterGraph(
        "set",
        "v2",
        1,
        [-1, 0, 1, 2, 3],
        [51] * 5,
        [5] * 5,
        [10, 11, 12],
        [-1, -1, -1],
        [0, 1, 2],
        [2, 3, 1],
        [0.8, 0.1, 0.4],
    )
    for method in (graph.shortest_path_to_any, graph.astar_path_to_any):
        assert method(-1, [0, 1, 3])["nodes"] == [-1, 0]
        assert method(-1, [-1, 0])["edges"] == []
        assert method(-1, [])["status"] == "invalid_target"
        assert method(-1, [99, -1])["status"] == "invalid_target"
        assert method(-1, [3])["status"] == "unreachable"
        assert method(-1, [0, 0]) == method(-1, [0])
        for bad in ([True], [1.0], [2**63]):
            with pytest.raises((ValueError, TypeError)):
                method(-1, bad)
    shortest = graph.shortest_path_with_risk_to_any(-1, [0, 1], [], [])
    safer = graph.risk_aware_path_to_any(-1, [0, 1], [], [], 10)
    assert shortest["nodes"][-1] == 0 and safer["nodes"][-1] == 1
    assert graph.shortest_path(-1, 0)["distance_m"] == 2


def test_colocated_physical_nodes_are_not_merged_and_corrupt_sidecars_are_rejected(tmp_path):
    import json

    from etl.providers.road_graph import RoadNodeRecord, coordinate_endpoints

    nodes = tuple(RoadNodeRecord(node_id=i, lat=51, lon=5) for i in range(1, 5))
    states = {
        str(i): {"osm_node_id": 10 if i < 3 else 20, "kind": "start" if i in (1, 3) else "arrival"}
        for i in range(1, 5)
    }
    path = tmp_path / "turn-states.json"
    path.write_text(json.dumps(states))
    endpoints = coordinate_endpoints(path, nodes)
    assert len(endpoints) == 2
    assert set(endpoints[0].arrival_node_ids).isdisjoint(endpoints[1].arrival_node_ids)
    for damage in ("missing", "extra-start", "no-start", "non-object", "coordinates"):
        bad = json.loads(json.dumps(states))
        positions = nodes
        if damage == "missing":
            del bad["4"]
        elif damage == "extra-start":
            bad["2"]["kind"] = "start"
        elif damage == "no-start":
            bad["1"]["kind"] = "arrival"
        elif damage == "non-object":
            bad["1"] = None
        else:
            positions = (*nodes[:3], nodes[3].model_copy(update={"lat": 52}))
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            coordinate_endpoints(path, positions)


@pytest.mark.parametrize("kind", ["no_straight_on", "only_straight_on"])
def test_independent_audit_detects_illegal_manoeuvres_without_using_compiler(kind):
    from etl.providers.road_graph import RoadEdgeRecord
    from scripts.audit_eu_turns import audit_restrictions

    nodes, physical = graph_parts(
        [
            (1, 0, 1, 10),
            (2, 1, 2, 10),
            (3, 1, 6, 99),
            (4, 2, 3, 20),
            (5, 3, 4, 30),
            (6, 2, 7, 10),
            (7, 3, 8, 20),
        ]
    )
    _, edges, states = expand_turns(nodes, physical, [])
    rule = relation(kind)
    rule["way_nodes"] = {"10": [0, 1, 2, 7], "20": [2, 3, 8], "30": [3, 4]}
    edge_map = {e["edge_id"]: RoadEdgeRecord.model_validate(e) for e in edges}

    def check(sequence):
        node = next(
            int(k) for k, s in states.items() if s["kind"] == "start" and s["osm_node_id"] == 0
        )
        route = {"nodes": [node], "edges": []}
        for physical_id in sequence:
            edge = next(
                e
                for e in edges
                if e["from_node"] == node
                and states[str(e["to_node"])]["incoming_edge_id"] == physical_id
            )
            route["edges"].append(edge["edge_id"])
            node = edge["to_node"]
            route["nodes"].append(node)
        return audit_restrictions(route, edge_map, [rule], states)

    assert not check([1, 3])
    assert bool(check([1, 2, 4, 5])) is kind.startswith("no_")
    assert bool(check([1, 2, 6])) is kind.startswith("only_")
    assert bool(check([1, 2, 4, 7])) is kind.startswith("only_")


def test_mandatory_via_outside_profile_blocks_only_its_actual_entry():
    from scripts.build_eu_osm_graph import normalize

    rule = relation("only_right_turn")
    rule["type"] = "relation"
    rule["tags"]["type"] = "restriction"
    document = {
        "elements": [
            *[{"type": "node", "id": i, "lat": 51, "lon": 5 + i / 100} for i in range(5)],
            {
                "type": "way",
                "id": 10,
                "nodes": [0, 1, 2],
                "tags": {"highway": "trunk", "oneway": "yes"},
            },
            {"type": "way", "id": 20, "nodes": [1, 3], "tags": {"highway": "residential"}},
            {
                "type": "way",
                "id": 30,
                "nodes": [3, 4],
                "tags": {"highway": "trunk", "oneway": "yes"},
            },
            rule,
        ]
    }
    nodes, edges, rules, _ = normalize(document)
    assert any(e["from_node"] == 0 and e["to_node"] == 1 for e in edges)
    _, expanded, states = expand_turns(nodes, edges, rules)
    constrained = {
        int(k) for k, s in states.items() if s["osm_node_id"] == 1 and s["kind"] == "arrival"
    }
    assert constrained and not any(e["from_node"] in constrained for e in expanded)
    neutral = next(
        int(k) for k, s in states.items() if s["osm_node_id"] == 1 and s["kind"] == "start"
    )
    assert any(e["from_node"] == neutral for e in expanded)
