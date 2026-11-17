"""Independent road-reference regressions; run even without native or PostgreSQL."""

import copy
import csv
import json
import shutil

import pytest

from scripts import verify_week14_routing as verifier
from scripts.verify_week14_routing import ROOT, validate_pair

SCOPES = ("baseline", "scenario")
VARIANTS = ("shortest", "safest")


@pytest.fixture
def geometry_pair(tmp_path, monkeypatch):
    examples = ROOT / "contracts/examples"
    pair = json.loads((examples / "route-risk-diagnostics.json").read_text())
    roads = json.loads((examples / "roads-preview.json").read_text())
    # A genuine temporary CSV snapshot supplies curved polylines with interior vertices.
    # Updating only API fixtures must never redefine the expected geometry.
    source = ROOT / "data/sample/dev-mini"
    target = tmp_path / "data/sample/dev-mini"
    target.mkdir(parents=True)
    for name in ("manifest.yaml", "road_nodes.csv"):
        shutil.copyfile(source / name, target / name)
    with (source / "road_edges.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    shapes = {}
    for row in rows:
        shape = json.loads(row["geometry"])
        lon, lat = [(a + b) / 2 for a, b in zip(shape[0], shape[-1], strict=True)]
        shape.insert(1, [lon, lat + 0.0002])
        row["geometry"] = json.dumps(shape)
        shapes[row["edge_id"]] = shape
    write_edges(target / "road_edges.csv", rows)
    for feature in roads["features"]:
        feature["geometry"]["coordinates"] = copy.deepcopy(shapes[feature["properties"]["edge_id"]])
    for branch in (pair["baseline"], pair["scenario"]):
        for variant in VARIANTS:
            for segment in branch["segments"][variant]:
                segment["geometry"]["coordinates"] = copy.deepcopy(shapes[segment["edge_id"]])
            rebuild(branch, variant)
    monkeypatch.setattr(verifier, "ROOT", tmp_path)
    return pair, roads


def write_edges(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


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
    validate_pair(pair, roads)
    selected["geometry"]["coordinates"][1][1] += 0.001
    rebuild(pair[scope], variant)
    with pytest.raises(ValueError, match="geometry differs from directed road shape"):
        validate_pair(pair, roads)


@pytest.mark.parametrize("edge_id", ("101", "103", "107"))
def test_consistent_road_and_route_forgery_is_rejected_by_csv(geometry_pair, edge_id):
    pair, roads = geometry_pair
    validate_pair(pair, roads)
    feature = next(f for f in roads["features"] if f["properties"]["edge_id"] == edge_id)
    feature["geometry"]["coordinates"][1][1] += 0.001
    for branch in (pair["baseline"], pair["scenario"]):
        for variant in VARIANTS:
            for segment in branch["segments"][variant]:
                if segment["edge_id"] == edge_id:
                    segment["geometry"] = copy.deepcopy(feature["geometry"])
            rebuild(branch, variant)
    with pytest.raises(ValueError, match="geometry differs from immutable snapshot shape"):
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


def test_snapshot_geometry_may_be_stored_in_reverse_without_mutation(geometry_pair, tmp_path):
    pair, roads = geometry_pair
    path = tmp_path / "data/sample/dev-mini/road_edges.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    row = next(row for row in rows if row["edge_id"] == "101")
    row["geometry"] = json.dumps(list(reversed(json.loads(row["geometry"]))))
    write_edges(path, rows)
    before = path.read_bytes()
    validate_pair(pair, roads)
    assert path.read_bytes() == before


def test_road_and_route_tolerances_do_not_accumulate(geometry_pair):
    pair, roads = geometry_pair
    for feature in roads["features"]:
        feature["geometry"]["coordinates"] = [
            [lon + 7.5e-8, lat + 7.5e-8] for lon, lat in feature["geometry"]["coordinates"]
        ]
    for branch in (pair["baseline"], pair["scenario"]):
        for variant in VARIANTS:
            for segment in branch["segments"][variant]:
                segment["geometry"]["coordinates"] = [
                    [lon + 1.5e-7, lat + 1.5e-7] for lon, lat in segment["geometry"]["coordinates"]
                ]
            rebuild(branch, variant)
    with pytest.raises(ValueError, match="geometry differs from directed road shape"):
        validate_pair(pair, roads)


def test_segment_and_full_route_tolerances_do_not_accumulate(geometry_pair):
    pair, roads = geometry_pair
    for branch in (pair["baseline"], pair["scenario"]):
        for variant in VARIANTS:
            for segment in branch["segments"][variant]:
                segment["geometry"]["coordinates"] = [
                    [lon + 7.5e-8, lat + 7.5e-8] for lon, lat in segment["geometry"]["coordinates"]
                ]
            rebuild(branch, variant)
            route = branch["comparison"][variant]
            route["geometry"]["coordinates"] = [
                [lon + 7.5e-8, lat + 7.5e-8] for lon, lat in route["geometry"]["coordinates"]
            ]
    with pytest.raises(
        ValueError, match="full-route geometry differs from immutable snapshot shape"
    ):
        validate_pair(pair, roads)
