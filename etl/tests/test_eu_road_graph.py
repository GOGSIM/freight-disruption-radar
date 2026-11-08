from __future__ import annotations

import json

import pytest

from scripts.build_eu_osm_graph import directions, expand_turns, normalize


@pytest.mark.parametrize(
    "tags,expected",
    [
        ({"highway": "motorway"}, (1,)),
        ({"highway": "motorway", "oneway": "no"}, (1, -1)),
        ({"highway": "trunk", "oneway": "-1"}, (-1,)),
        ({"highway": "trunk", "junction": "roundabout"}, (1,)),
        ({"highway": "trunk"}, (1, -1)),
        ({"highway": "trunk", "access": "private"}, ()),
        ({"highway": "trunk", "access": "no", "motor_vehicle": "yes"}, (1, -1)),
        ({"highway": "trunk", "oneway": "reversible"}, ()),
        ({"highway": "motorway", "access:conditional": "no @ wet"}, ()),
        ({"highway": "motorway", "maxspeed:conditional": "80 @ wet"}, (1,)),
    ],
)
def test_static_motor_vehicle_profile(tags, expected):
    assert directions(tags) == expected


def test_contraction_keeps_real_shape_and_deterministic_ids():
    document = {
        "elements": [
            {"type": "node", "id": 1, "lat": 51, "lon": 5},
            {"type": "node", "id": 2, "lat": 51.01, "lon": 5.01},
            {"type": "node", "id": 3, "lat": 51.02, "lon": 5},
            {"type": "way", "id": 77, "nodes": [1, 2, 3], "tags": {"highway": "motorway"}},
        ]
    }
    first = normalize(document)
    assert first == normalize({"elements": list(reversed(document["elements"]))})
    nodes, edges, _, _ = first
    assert len(nodes) == 2 and len(edges) == 1
    assert edges[0]["geometry"] == [[5, 51], [5.01, 51.01], [5, 51.02]]
    assert edges[0]["distance_m"] > 2000
    assert -(2**63) <= edges[0]["edge_id"] < 2**63
    document["elements"][1]["lon"] = float("nan")
    with pytest.raises(ValueError, match="coordinate"):
        normalize(document)


def test_via_way_rule_preserves_legal_approach_instead_of_deleting_the_road():
    nodes = [{"node_id": i, "lat": 51, "lon": 5 + i * 0.01} for i in range(5)]
    edges = [
        {
            "edge_id": i,
            "from_node": a,
            "to_node": b,
            "osm_way_id": way,
            "geometry": [[5 + a * 0.01, 51], [5 + b * 0.01, 51]],
            "distance_m": 10,
            "fixture_risk": 0,
            "road_class": "trunk",
        }
        for i, a, b, way in [(1, 0, 1, 10), (2, 4, 1, 11), (3, 1, 2, 20), (4, 2, 3, 30)]
    ]
    relation = {
        "id": 100,
        "tags": {"restriction": "no_straight_on"},
        "members": [
            {"type": "way", "ref": 10, "role": "from"},
            {"type": "way", "ref": 20, "role": "via"},
            {"type": "way", "ref": 30, "role": "to"},
        ],
    }
    _, expanded, states = expand_turns(nodes, edges, [relation])
    via_forbidden = {int(k) for k, v in states.items() if v["history"] == (10, 20)}
    via_legal = {
        int(k) for k, v in states.items() if v["incoming_way_id"] == 20 and not v["history"]
    }
    assert via_forbidden and via_legal
    assert not any(e["from_node"] in via_forbidden and e["osm_way_id"] == 30 for e in expanded)
    assert any(e["from_node"] in via_legal and e["osm_way_id"] == 30 for e in expanded)
    assert expand_turns(nodes, list(reversed(edges)), [relation]) == expand_turns(
        nodes, edges, [relation]
    )
    # An only-via relation constrains entry into the via chain as well as its exit.
    relation["tags"]["restriction"] = "only_straight_on"
    alternative = {**edges[2], "edge_id": 5, "osm_way_id": 99}
    _, expanded, states = expand_turns(nodes, [*edges, alternative], [relation])
    incoming = {int(k) for k, v in states.items() if v["incoming_way_id"] == 10}
    assert not any(e["from_node"] in incoming and e["osm_way_id"] == 99 for e in expanded)
    assert any(e["from_node"] in incoming and e["osm_way_id"] == 20 for e in expanded)


def test_source_pin_and_archive_metadata_are_explicit():
    from scripts.materialize_eu_graph import RELEASE

    source = json.loads((RELEASE / "source.json").read_text(encoding="utf-8"))
    release = json.loads((RELEASE / "release.json").read_text(encoding="utf-8"))
    assert source["sha256"] == release["source_sha256"]
    assert source["file_size"] == 70_402_501
    assert source["osm_timestamp"] == "2026-11-08T11:08:07Z"
