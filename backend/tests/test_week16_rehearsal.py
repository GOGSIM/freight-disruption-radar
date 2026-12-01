"""W16 road controls use real native REST, including full EU coordinate target sets."""

import importlib.util
import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from scripts import verify_week14_routing as w14
from scripts import verify_week16_routing as w16
from scripts.materialize_eu_graph import materialize


def test_missing_policy_stops_rehearsal_before_publications(monkeypatch, tmp_path):
    freeze = tmp_path / "freeze.json"
    freeze.write_text(json.dumps({"format": "router-component-freeze-v1"}), encoding="utf-8")
    monkeypatch.setattr(w14, "ok", lambda path: ({"endpoint_policy": None}, {}))
    capture = Mock()
    monkeypatch.setattr(w14, "capture", capture)

    with pytest.raises(ValueError, match="configure ROUTING_ENDPOINT_POLICIES_JSON"):
        w16.demonstrate(tmp_path / "report.json", "a" * 40, freeze)

    capture.assert_not_called()
    assert not (tmp_path / "report.json").exists()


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

        def call(path, payload=None):
            response = client.request("GET" if payload is None else "POST", path, json=payload)
            return response.status_code, response.json(), dict(response.headers)

        monkeypatch.setattr(w14, "call", call)
        records = w16.road_controls()
        assert len(records) == 7
        assert records[0]["response"]["shortest"]["distance_m"] == pytest.approx(1082.754)
        assert len({r["case"] for r in records}) == 7
        assert any(r["request"].get("origin", {}).get("lat") == 50.1284144 for r in records)

        def foreign_graph(path, payload=None):
            status, body, headers = call(path, payload)
            body["graph_version"] = "foreign-graph-v1"
            return status, body, headers

        monkeypatch.setattr(w14, "call", foreign_graph)
        with pytest.raises(ValueError, match="graph or route status changed"):
            w16.road_controls()

        # A configured test policy must never become an implicit application default.
        monkeypatch.setenv("ROUTING_ENDPOINT_POLICIES_JSON", "[]")
        unconfigured = create_app(router_registry=client.app.state.router_registry)
        eu_request = next(row["request"] for row in records if row["case"].startswith("eu:"))
        with TestClient(unconfigured) as default_client:
            rejected = default_client.post("/api/v1/routes/compare", json=eu_request)
        assert rejected.status_code == 503
        assert rejected.json()["error"]["details"]["reason_code"] == "endpoint_policy_unavailable"
