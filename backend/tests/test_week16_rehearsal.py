"""W16 road controls use real native REST, including full EU coordinate target sets."""

import importlib.util

import pytest
from fastapi.testclient import TestClient

from scripts import verify_week14_routing as w14
from scripts import verify_week16_routing as w16
from scripts.materialize_eu_graph import materialize


@pytest.mark.skipif(
    importlib.util.find_spec("freight_router_py") is None, reason="native module required"
)
def test_packaged_road_rehearsal_and_foreign_graph_rejection(monkeypatch, tmp_path):
    manifest = materialize(tmp_path / "eu")
    monkeypatch.setenv("ROUTING_EU_GRAPH_MANIFEST", str(manifest))
    monkeypatch.setenv("ROUTING_GEOMETRY_SOURCE", "file")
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
