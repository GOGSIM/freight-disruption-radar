"""Routing consumer checkpoint before/after a disposable database restore.

Only capture creates scenarios/predictions. Verify reads their immutable results
and reruns base-only controls; it must not perform inference or publish anything.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend.app.route_diagnostics import DiagnosticResponse
from backend.app.schemas import LineStringGeometry, RiskExplanationResponse, RouteComparisonResponse
from etl.providers.road_graph import load_road_graph_snapshot
from ml.training.pipeline import METADATA_FILENAME, MODEL_FILENAME

ROOT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:8000"
ROUTE = {"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"}
RISK = {"hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD", "impact_version": "intersects-v1"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def call(path, payload=None, *, headers=None):
    request = Request(
        API + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Request-ID": "week14-routing",
            **(headers or {}),
        },
    )
    try:
        response = urlopen(request, timeout=30)
    except HTTPError as exc:
        response = exc
    with response:
        return (
            response.status,
            json.load(response),
            {k.lower(): v for k, v in response.headers.items()},
        )


def ok(path, payload=None, *, headers=None):
    options = {"headers": headers} if headers is not None else {}
    status, body, response_headers = call(path, payload, **options)
    require(status in (200, 201), f"{path} returned HTTP {status}: {body}")
    return body, response_headers


def ready():
    for _ in range(90):
        try:
            status, body, _ = call("/health/ready")
            if status == 200 and body.get("ok") is True:
                return
        except (OSError, URLError):
            pass
        time.sleep(2)
    raise ValueError("routing checkpoint API is not ready")


def identity():
    import freight_router_py as native

    artifact = Path(os.environ["RISK_ARTIFACT_DIR"])
    files = {
        name: ROOT / "data/sample/dev-mini" / name
        for name in ("manifest.yaml", "road_nodes.csv", "road_edges.csv")
    }
    files.update(
        model=artifact / MODEL_FILENAME,
        metadata=artifact / METADATA_FILENAME,
        native=Path(native.__file__),
    )
    require(hasattr(native.RouterGraph, "compare_diagnostics"), "fresh W12 native module required")
    return {
        "sha256": {name: digest(path) for name, path in files.items()},
        "native_build": native.build_metadata,
    }


def database_counts():
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        row = connection.execute(
            "SELECT (SELECT count(*) FROM ml.prediction_batches),"
            "(SELECT count(*) FROM ml.risk_predictions),"
            "(SELECT count(*) FROM analytics.scenario_results)"
        ).fetchone()
    return list(row)


def controls():
    result = {}
    for name, payload, status, edges in (
        ("forward", ROUTE, 200, ["101", "103", "105"]),
        (
            "reverse",
            {**ROUTE, "origin_node_id": "6", "destination_node_id": "1"},
            200,
            ["106", "104", "102"],
        ),
        ("zero", {**ROUTE, "destination_node_id": "1"}, 200, []),
        ("unknown", {**ROUTE, "destination_node_id": "999999"}, 422, None),
        (
            "eu-risk-guard",
            {**ROUTE, "data_pack": "eu-nl-de-be-2024", "risk_context": RISK},
            503,
            None,
        ),
    ):
        path = (
            "/api/v1/routes/compare-diagnostics"
            if name == "eu-risk-guard"
            else "/api/v1/routes/compare"
        )
        actual, body, _ = call(path, payload)
        require(actual == status, f"{name} control returned {actual}, expected {status}")
        if status == 200:
            validated = RouteComparisonResponse.model_validate(body)
            require(validated.shortest.edge_ids == edges, f"{name} directed path changed")
            require(validated.safest.status == "unavailable", "base-only control performed ML")
            if name == "zero":
                require(validated.shortest.geometry is None, "zero route invented a shape")
            result[name] = body
        else:
            result[name] = {"status": actual, "code": body.get("error", {}).get("code")}
    return result


def publish(overrides):
    resolved, _ = ok(
        "/api/v1/scenarios/resolve-edges",
        {
            "data_pack": "dev-mini",
            "graph_version": "dev-mini-v1",
            "edge_ids": [item["edge_id"] for item in overrides],
        },
    )
    record, _ = ok(
        "/api/v1/scenarios",
        {
            **{key: resolved[key] for key in ("data_pack", "graph_version", "network_release_id")},
            "name": "W14 routing checkpoint",
            "overrides": overrides,
        },
    )
    return record["id"]


def same_position(left, right):
    return all(abs(a - b) <= 1e-7 for a, b in zip(left, right, strict=True))


def same_shape(left, right):
    return len(left) == len(right) and all(
        same_position(a, b) for a, b in zip(left, right, strict=True)
    )


def orient_shape(coordinates, origin, destination, label):
    if same_position(coordinates[0], origin) and same_position(coordinates[-1], destination):
        return coordinates
    if same_position(coordinates[-1], origin) and same_position(coordinates[0], destination):
        return list(reversed(coordinates))
    raise ValueError(f"{label} shape differs from directed graph endpoints")


def directed_roads(roads):
    """Verify fetched roads against full immutable CSV shapes and return the CSV oracle."""
    snapshot = load_road_graph_snapshot(ROOT / "data/sample/dev-mini/manifest.yaml")
    require(roads["graph_version"] == snapshot.graph_version, "road graph identity changed")
    features = roads["features"]
    shapes = {f["properties"]["edge_id"]: f["geometry"] for f in features}
    require(
        len(shapes) == len(features) and set(shapes) == {str(e.edge_id) for e in snapshot.edges},
        "road layer IDs are missing, duplicated or foreign",
    )
    positions = {node.node_id: (node.lon, node.lat) for node in snapshot.nodes}
    reference = {}
    for edge in snapshot.edges:
        origin, destination = positions[edge.from_node], positions[edge.to_node]
        require(edge.geometry is not None, f"snapshot road {edge.edge_id} is missing geometry")
        expected = orient_shape(
            LineStringGeometry(type="LineString", coordinates=edge.geometry).coordinates,
            origin,
            destination,
            f"snapshot road {edge.edge_id}",
        )
        fetched = orient_shape(
            LineStringGeometry.model_validate(shapes[str(edge.edge_id)]).coordinates,
            origin,
            destination,
            f"road {edge.edge_id}",
        )
        require(
            same_shape(fetched, expected),
            f"road {edge.edge_id} geometry differs from immutable snapshot shape",
        )
        # Both API layers are checked against CSV directly, so tolerances cannot accumulate.
        reference[str(edge.edge_id)] = (edge, expected)
    return snapshot, reference


def validate_pair(body, roads):
    pair = DiagnosticResponse.model_validate(body)
    snapshot, reference = directed_roads(roads)
    require(
        pair.context.graph_version == snapshot.graph_version
        and pair.context.data_pack == snapshot.data_pack_id,
        "diagnostic and road graph identity differ",
    )
    for branch in (pair.baseline, pair.scenario):
        if branch is None or branch.status != "ok":
            continue
        for name in ("shortest", "safest"):
            route, segments = getattr(branch.comparison, name), getattr(branch.segments, name)
            points = []
            reference_points = []
            for segment in segments:
                require(segment.edge_id in reference, "segment references an unknown road")
                edge, expected = reference[segment.edge_id]
                require(
                    segment.from_node_id == str(edge.from_node)
                    and segment.to_node_id == str(edge.to_node),
                    f"segment {segment.edge_id} directed node IDs differ from road",
                )
                coordinates = segment.geometry.coordinates
                require(
                    same_shape(coordinates, expected),
                    f"segment {segment.edge_id} geometry differs from directed road shape",
                )
                require(
                    not points or same_position(points[-1], coordinates[0]),
                    "disconnected directed trace",
                )
                points.extend(coordinates[1:] if points else coordinates)
                reference_points.extend(expected[1:] if reference_points else expected)
            if route.status == "ok":
                returned = route.geometry.coordinates if route.geometry else []
                require(
                    same_shape(returned, points),
                    "segment and full-route geometry differ",
                )
                require(
                    same_shape(returned, reference_points),
                    "full-route geometry differs from immutable snapshot shape",
                )
    return pair


def capture(path):
    ready()
    roads, _ = ok("/api/v1/roads?data_pack=dev-mini")
    before = controls()
    records = []
    for name, overrides in (
        ("block", [{"edge_id": "107", "blocked": True}]),
        ("zero-risk", [{"edge_id": str(edge), "risk_override": 0} for edge in (101, 103, 105)]),
        ("unreachable", [{"edge_id": str(edge), "blocked": True} for edge in (101, 107)]),
        ("lambda-zero", [{"edge_id": "103", "risk_override": 1}]),
    ):
        sid = publish(overrides)
        # Omitted lambda exercises server default 2; explicit zero must remain zero.
        risk = {**RISK, "risk_lambda": 0} if name == "lambda-zero" else RISK
        body, headers = ok(
            "/api/v1/routes/compare-diagnostics",
            {**ROUTE, "risk_context": risk, "scenario_id": sid},
        )
        pair = validate_pair(body, roads)
        require(
            pair.context.risk_lambda == (0 if name == "lambda-zero" else 2),
            "server default/explicit lambda changed",
        )
        require(
            pair.baseline.comparison.shortest.edge_ids == ["101", "103", "105"],
            "scenario changed independent baseline",
        )
        require(
            pair.baseline.comparison.safest.edge_ids
            == (["101", "103", "105"] if name == "lambda-zero" else ["107", "109", "111"]),
            "trusted synthetic ML baseline changed",
        )
        if name == "unreachable":
            require(pair.scenario.status == "unreachable", "no-exit scenario became reachable")
        else:
            require(
                pair.scenario.comparison.safest.edge_ids == ["101", "103", "105"],
                "model/manual/block routing priority changed",
            )
        if name == "zero-risk":
            require(
                all(
                    s.manual_risk == 0 and s.source == "scenario"
                    for s in pair.scenario.segments.safest
                ),
                "explicit zero risk lost",
            )
        rid = headers["x-scenario-result-id"]
        stored, _ = ok(f"/api/v1/scenarios/{sid}/results/{rid}")
        require(stored["response"] == body, "persisted diagnostic pair differs")
        edge = pair.baseline.segments.shortest[0]
        explanation, _ = ok(
            f"/api/v1/risk/explanations/{pair.context.batch_fingerprint}/{edge.edge_id}"
        )
        explained = RiskExplanationResponse.model_validate(explanation)
        require(
            explained.model_version == pair.context.model_version
            and explained.graph_version == pair.context.graph_version
            and explained.batch_fingerprint == pair.context.batch_fingerprint
            and explained.edge_id == edge.edge_id
            and abs(explained.probability - edge.model_risk) < 1e-7,
            "explanation does not belong to the routing prediction",
        )
        records.append(
            {
                "scenario_id": sid,
                "result_id": rid,
                "overrides": overrides,
                "stored": stored,
                "explanation": explanation,
            }
        )
    checkpoint = {
        "format": "week14-routing-restore-v1",
        "identity": identity(),
        "roads": roads,
        "controls": before,
        "records": records,
        "counts": database_counts(),
    }
    path.write_text(json.dumps(checkpoint, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"W14 routing captured {len(records)} ML/scenario pairs; sha256={digest(path)}")


def verify(path):
    ready()
    checkpoint = json.loads(path.read_text(encoding="utf-8"))
    require(checkpoint["format"] == "week14-routing-restore-v1", "unknown checkpoint version")
    require(checkpoint["identity"] == identity(), "native, graph or artifact identity changed")
    require(checkpoint["counts"] == database_counts(), "restored publication counts differ")
    roads, _ = ok("/api/v1/roads?data_pack=dev-mini")
    require(checkpoint["roads"] == roads, "routing map snapshot changed after restore")
    require(checkpoint["controls"] == controls(), "base routing controls changed after restore")
    for item in checkpoint["records"]:
        stored, _ = ok(f"/api/v1/scenarios/{item['scenario_id']}/results/{item['result_id']}")
        require(stored == item["stored"], "saved diagnostic pair changed after restore")
        validate_pair(stored["response"], roads)
        explanation = item["explanation"]
        actual, _ = ok(
            f"/api/v1/risk/explanations/{explanation['batch_fingerprint']}/{explanation['edge_id']}"
        )
        require(actual == explanation, "saved routing explanation changed after restore")
    require(
        checkpoint["counts"] == database_counts(),
        "verification performed new inference/publication",
    )
    print(f"W14 routing clean restore verified; sha256={digest(path)}; no new inference")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("capture", "verify"))
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    (capture if args.action == "capture" else verify)(args.checkpoint)


if __name__ == "__main__":
    main()
