"""W16 road controls use real native REST, including full EU coordinate target sets."""

import importlib.util
import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from scripts import verify_week14_routing as w14
from scripts import verify_week16_routing as w16
from scripts.materialize_eu_graph import materialize


@pytest.mark.parametrize(
    "inventory",
    [
        {"format": "router-component-freeze-v1"},
        {
            "format": "w17-component-candidate-v1",
            "status": "component-candidate",
            "component": "router",
        },
    ],
)
def test_missing_policy_stops_rehearsal_before_publications(monkeypatch, tmp_path, inventory):
    freeze = tmp_path / "freeze.json"
    freeze.write_text(json.dumps(inventory), encoding="utf-8")
    monkeypatch.setattr(w14, "ok", lambda path: ({"endpoint_policy": None}, {}))
    capture = Mock()
    monkeypatch.setattr(w14, "capture", capture)

    with pytest.raises(ValueError, match="configure ROUTING_ENDPOINT_POLICIES_JSON"):
        w16.demonstrate(tmp_path / "report.json", "a" * 40, freeze)

    capture.assert_not_called()
    assert not (tmp_path / "report.json").exists()


@pytest.mark.parametrize(
    "inventory",
    [
        {"format": "w17-component-freeze-set-v1", "component": "router"},
        {
            "format": "w17-component-candidate-v1",
            "status": "component-candidate",
            "component": "backend",
        },
    ],
)
def test_rehearsal_rejects_unselected_or_wrong_component_inventory(
    monkeypatch, tmp_path, inventory
):
    freeze = tmp_path / "freeze.json"
    freeze.write_text(json.dumps(inventory), encoding="utf-8")
    preflight = Mock()
    monkeypatch.setattr(w16, "endpoint_policy_context", preflight)
    with pytest.raises(ValueError, match="export the checked W17 router candidate"):
        w16.demonstrate(tmp_path / "report.json", "a" * 40, freeze)
    preflight.assert_not_called()


@pytest.mark.parametrize("field,value", [("graph_version", "stale"), ("network_release_id", "1")])
def test_policy_preflight_rejects_stale_runtime_identity(monkeypatch, field, value):
    policy = json.loads(w16.TEST_ENDPOINT_POLICIES.read_text(encoding="utf-8"))[0]
    caps = {
        "id": policy["data_pack"],
        "graph": {key: policy[key] for key in ("graph_version", "network_release_id")},
        "endpoint_policy": {"version": policy["version"], "max_snap_distance_m": 1000},
    }
    caps["graph"][field] = value
    monkeypatch.setattr(w14, "ok", lambda path: (caps, {}))

    with pytest.raises(ValueError, match="graph/network identity changed"):
        w16.endpoint_policy_context()


@pytest.mark.parametrize(
    "field,value",
    [
        ("endpoint_policy_version", "changed"),
        ("max_snap_distance_m", 2000),
        ("bbox", [4.2, 49.9, 8.9, 52.0]),
    ],
)
def test_changed_policy_stops_before_road_controls(monkeypatch, field, value):
    original = {
        "data_pack": "eu-nl-de-be-2024",
        "graph_version": "test-graph",
        "network_release_id": "1",
        "endpoint_policy_version": "test-policy",
        "max_snap_distance_m": 1000,
        "bbox": [4.3, 49.9, 8.9, 52.0],
    }
    monkeypatch.setattr(w16, "endpoint_policy_context", lambda: {**original, field: value})
    counts = Mock()
    monkeypatch.setattr(w14, "database_counts", counts)

    with pytest.raises(ValueError, match="endpoint policy changed during W16"):
        w16.road_controls(original)

    counts.assert_not_called()


def test_policy_context_copies_live_coverage_bbox(monkeypatch):
    policy = json.loads(w16.TEST_ENDPOINT_POLICIES.read_text(encoding="utf-8"))[0]
    caps = {
        "id": policy["data_pack"],
        "graph": {key: policy[key] for key in ("graph_version", "network_release_id")},
        "endpoint_policy": {"version": policy["version"], "max_snap_distance_m": 1000},
        "coverage": {"bbox": list(policy["bbox"])},
    }
    monkeypatch.setattr(w14, "ok", lambda path: (caps, {}))
    before = w16.endpoint_policy_context()
    caps["coverage"]["bbox"][0] = 4.2
    after = w16.endpoint_policy_context()
    assert before != after
    assert before["bbox"] == [4.3, 49.9, 8.9, 52.0]
    assert after["bbox"] == [4.2, 49.9, 8.9, 52.0]


@pytest.mark.skipif(
    importlib.util.find_spec("freight_router_py") is None, reason="native module required"
)
def test_packaged_road_rehearsal_and_foreign_graph_rejection(monkeypatch, tmp_path):
    manifest = materialize(tmp_path / "eu")
    monkeypatch.setenv("ROUTING_EU_GRAPH_MANIFEST", str(manifest))
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "file")
    monkeypatch.setenv(
        "ROUTING_ENDPOINT_POLICIES_JSON", w16.TEST_ENDPOINT_POLICIES.read_text(encoding="utf-8")
    )
    monkeypatch.delenv("DATABASE_URL", raising=False)
    from backend.app.main import create_app

    # Publication counts require PostGIS in CI. Locally only the HTTP/native path is real.
    monkeypatch.setattr(w14, "database_counts", lambda: [0, 0, 0])
    with TestClient(create_app()) as client:

        def call(path, payload=None, *, headers=None):
            response = client.request(
                "GET" if payload is None else "POST", path, json=payload, headers=headers
            )
            return response.status_code, response.json(), dict(response.headers)

        monkeypatch.setattr(w14, "call", call)
        records = w16.road_controls()
        assert len(records) == 7
        assert records[0]["response"]["shortest"]["distance_m"] == pytest.approx(1082.754)
        assert len({r["case"] for r in records}) == 7
        assert any(r["request"].get("origin", {}).get("lat") == 50.1284144 for r in records)

        def foreign_graph(path, payload=None, *, headers=None):
            status, body, headers = call(path, payload, headers=headers)
            body["graph_version"] = "foreign-graph-v1"
            return status, body, headers

        with monkeypatch.context() as altered:
            altered.setattr(w14, "call", foreign_graph)
            with pytest.raises(ValueError, match="graph or route status changed"):
                w16.road_controls()

        registry = client.app.state.router_registry
        policy = registry.endpoint_policies["eu-nl-de-be-2024"]
        # Both routes remain numerically valid after either config change. A successful
        # control must still belong to the originally selected policy, not the new one.
        for update, error in [
            ({"version": "changed", "max_snap_distance_m": 2000}, "HTTP 409"),
            ({"max_snap_distance_m": 2000}, "endpoint policy changed during W16"),
            ({"bbox": (4.2, 49.9, 8.9, 52.0)}, "endpoint policy changed during W16"),
        ]:
            coordinate_headers = []
            changed_routes = []
            registry.endpoint_policies[policy.data_pack] = policy

            def change_during_coordinates(
                path,
                payload=None,
                *,
                headers=None,
                update=update,
                coordinate_headers=coordinate_headers,
                changed_routes=changed_routes,
            ):
                if payload is not None and "origin" in payload:
                    if not coordinate_headers:
                        registry.endpoint_policies[policy.data_pack] = policy.model_copy(
                            update=update
                        )
                    coordinate_headers.append(headers)
                reply = call(path, payload, headers=headers)
                if payload is not None:
                    changed_routes.append(reply[0])
                return reply

            with monkeypatch.context() as altered:
                altered.setattr(w14, "call", change_during_coordinates)
                with pytest.raises(ValueError, match=error):
                    w16.road_controls()

            assert coordinate_headers and all(
                h
                == {
                    "If-Routing-Graph-Version": policy.graph_version,
                    "If-Routing-Network-Release": policy.network_release_id,
                    "If-Endpoint-Policy-Version": policy.version,
                }
                for h in coordinate_headers
            )
            if "version" in update:
                assert changed_routes == [200, 409]  # Stop on the first stale EU request.
            else:
                assert changed_routes == [200] * 7  # Numeric checks alone miss this drift.

        # A configured test policy must never become an implicit application default.
        monkeypatch.setenv("ROUTING_ENDPOINT_POLICIES_JSON", "[]")
        unconfigured = create_app(router_registry=client.app.state.router_registry)
        eu_request = next(row["request"] for row in records if row["case"].startswith("eu:"))
        with TestClient(unconfigured) as default_client:
            rejected = default_client.post("/api/v1/routes/compare", json=eu_request)
        assert rejected.status_code == 503
        assert rejected.json()["error"]["details"]["reason_code"] == "endpoint_policy_unavailable"
