"""Independent road-reference regressions; run even without native or PostgreSQL."""

import copy
import json

import pytest

from scripts.verify_week14_routing import ROOT, validate_pair

SCOPES = ("baseline", "scenario")
VARIANTS = ("shortest", "safest")


@pytest.fixture
def geometry_pair():
    examples = ROOT / "contracts/examples"
    pair = json.loads((examples / "route-risk-diagnostics.json").read_text())
    roads = json.loads((examples / "roads-preview.json").read_text())
    return pair, roads


def rebuild(branch, variant):
    coordinates = []
    for segment in branch["segments"][variant]:
        shape = segment["geometry"]["coordinates"]
        coordinates.extend(shape[1:] if coordinates else shape)
    branch["comparison"][variant]["geometry"]["coordinates"] = coordinates


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("variant", VARIANTS)
def test_consistent_forgery_of_segments_and_full_route_is_rejected(geometry_pair, scope, variant):
    pair, roads = geometry_pair
    branch = pair[scope]
    for segment in branch["segments"][variant]:
        segment["geometry"]["coordinates"] = [[0, 0], [0, 0]]
    rebuild(branch, variant)
    with pytest.raises(ValueError, match="geometry differs from directed road shape"):
        validate_pair(pair, roads)


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("variant", VARIANTS)
def test_wrong_interior_is_rejected_even_with_correct_endpoints(geometry_pair, scope, variant):
    pair, roads = geometry_pair
    selected = pair[scope]["segments"][variant][0]
    feature = next(
        f for f in roads["features"] if f["properties"]["edge_id"] == selected["edge_id"]
    )
    shape = feature["geometry"]["coordinates"]
    midpoint = [(a + b) / 2 for a, b in zip(shape[0], shape[-1], strict=True)]
    shape.insert(1, midpoint)
    # First establish a valid polyline reference across every occurrence of this EdgeId.
    for branch in (pair["baseline"], pair["scenario"]):
        for name in VARIANTS:
            for segment in branch["segments"][name]:
                if segment["edge_id"] == selected["edge_id"]:
                    segment["geometry"]["coordinates"] = copy.deepcopy(shape)
            rebuild(branch, name)
    validate_pair(pair, roads)
    selected["geometry"]["coordinates"][1][1] += 0.001
    rebuild(pair[scope], variant)
    with pytest.raises(ValueError, match="geometry differs from directed road shape"):
        validate_pair(pair, roads)


@pytest.mark.parametrize("edge_id", ("101", "103", "107"))
def test_reversed_stored_road_shape_is_oriented_without_mutating_input(geometry_pair, edge_id):
    pair, roads = geometry_pair
    feature = next(f for f in roads["features"] if f["properties"]["edge_id"] == edge_id)
    feature["geometry"]["coordinates"].reverse()
    before = copy.deepcopy((pair, roads))
    validate_pair(pair, roads)
    assert (pair, roads) == before


def test_reversed_single_segment_cannot_hide_behind_continuity(geometry_pair):
    pair, roads = geometry_pair
    pair["scenario"] = pair["context"]["scenario_id"] = None
    pair["context"]["request"]["scenario_id"] = None
    pair["context"]["request"]["destination_node_id"] = "2"
    branch = pair["baseline"]
    for variant in VARIANTS:
        segment = branch["segments"][variant][0]
        branch["segments"][variant] = [segment]
        branch["comparison"][variant].update(
            edge_ids=[segment["edge_id"]],
            distance_m=segment["distance_m"],
            weighted_risk=round(segment["effective_risk"], 6),
            max_edge_risk=round(segment["effective_risk"], 6),
        )
        rebuild(branch, variant)
    validate_pair(pair, roads)
    branch["segments"]["shortest"][0]["geometry"]["coordinates"].reverse()
    rebuild(branch, "shortest")
    with pytest.raises(ValueError, match="geometry differs from directed road shape"):
        validate_pair(pair, roads)


def test_segment_node_direction_must_match_its_edge_id(geometry_pair):
    pair, roads = geometry_pair
    segment = pair["baseline"]["segments"]["shortest"][0]
    segment["from_node_id"], segment["to_node_id"] = segment["to_node_id"], segment["from_node_id"]
    with pytest.raises(ValueError, match="directed node IDs differ from road"):
        validate_pair(pair, roads)


@pytest.mark.parametrize("change", ("missing", "duplicate", "foreign-graph", "bad-endpoints"))
def test_invalid_road_reference_cannot_certify_a_pair(geometry_pair, change):
    pair, roads = geometry_pair
    if change == "missing":
        roads["features"].pop(0)
    elif change == "duplicate":
        roads["features"].append(copy.deepcopy(roads["features"][0]))
    elif change == "foreign-graph":
        roads["graph_version"] = "foreign"
    else:
        roads["features"][0]["geometry"]["coordinates"] = [[0, 0], [0, 0]]
    with pytest.raises(ValueError, match="road"):
        validate_pair(pair, roads)


def test_road_coordinate_tolerance_accepts_serialization_noise(geometry_pair):
    pair, roads = geometry_pair
    for branch in (pair["baseline"], pair["scenario"]):
        for variant in VARIANTS:
            for segment in branch["segments"][variant]:
                segment["geometry"]["coordinates"] = [
                    [lon + 5e-8, lat + 5e-8] for lon, lat in segment["geometry"]["coordinates"]
                ]
            rebuild(branch, variant)
    validate_pair(pair, roads)
