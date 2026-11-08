"""An ambiguous via-way relation must never publish a first-exit-only graph."""

import pytest

from etl.tests.test_eu_turn_endpoints import graph_parts, relation
from scripts.audit_eu_turns import audit_restrictions
from scripts.build_eu_osm_graph import expand_turns


def fixture(stage, kind, geometry=True):
    if stage == "entry":
        spec = [
            (1, 0, 1, 10),
            (2, 1, 2, 10),
            (3, 1, 3, 20),
            (4, 3, 2, 20),
            (5, 2, 4, 20),
            (6, 4, 5, 30),
        ]
    elif stage == "middle":
        spec = [
            (1, 0, 1, 10),
            (2, 1, 2, 20),
            (3, 2, 3, 20),
            (4, 2, 4, 25),
            (5, 4, 3, 25),
            (6, 3, 5, 25),
            (7, 5, 6, 30),
        ]
    else:
        # Reviewer example: via 20 runs A→B→C; to 30 intersects at both B and C.
        spec = [
            (1, 0, 1, 10),
            (2, 1, 2, 20),
            (3, 2, 3, 20),
            (4, 2, 4, 30),
            (5, 4, 3, 30),
            (6, 3, 5, 30),
        ]
    nodes, edges = graph_parts(spec)
    rule = relation(kind)
    if stage == "middle":
        rule["members"].insert(2, {"type": "way", "ref": 25, "role": "via"})
    if geometry:
        rule["way_nodes"] = {
            str(way): list(dict.fromkeys(n for _, a, b, w in spec if w == way for n in (a, b)))
            for way in {w for _, _, _, w in spec}
        }
    return nodes, edges, rule


@pytest.mark.parametrize("kind", ["no_straight_on", "only_straight_on"])
@pytest.mark.parametrize("stage", ["entry", "middle", "exit"])
@pytest.mark.parametrize("geometry", [True, False])
def test_compiler_rejects_multiple_junctions_before_publishing(kind, stage, geometry):
    nodes, edges, rule = fixture(stage, kind, geometry)
    with pytest.raises(ValueError, match="Ambiguous via-way relation 100"):
        expand_turns(nodes, edges, [rule])


@pytest.mark.parametrize("kind", ["no_straight_on", "only_straight_on"])
@pytest.mark.parametrize("stage", ["entry", "middle", "exit"])
def test_auditor_rejects_ambiguity_even_for_route_stopping_before_exit(kind, stage):
    nodes, edges, rule = fixture(stage, kind)
    _, _, states = expand_turns(nodes, edges, [])
    start = next(int(key) for key, state in states.items() if state["kind"] == "start")
    with pytest.raises(ValueError, match="Ambiguous via-way relation 100"):
        audit_restrictions({"nodes": [start], "edges": []}, {}, [rule], states)


def test_motorcar_exception_does_not_reject_an_inapplicable_relation():
    nodes, edges, rule = fixture("exit", "only_straight_on")
    rule["tags"]["except"] = "motorcar"
    _, _, states = expand_turns(nodes, edges, [rule])
    start = next(int(key) for key, state in states.items() if state["kind"] == "start")
    assert audit_restrictions({"nodes": [start], "edges": []}, {}, [rule], states) == []
