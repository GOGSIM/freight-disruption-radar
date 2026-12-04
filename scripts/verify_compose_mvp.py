"""Black-box checks for the clean Week 8 Compose MVP."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

# The normal smoke exercises the browser's gateway, not just the API host port.
# API_ORIGIN is an explicit escape hatch for a separate API-only rehearsal.
API = os.getenv("API_ORIGIN") or "http://127.0.0.1:" + os.getenv("FRONTEND_PORT", "8080")


def json_request(path: str, payload: dict[str, object] | None = None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        API + path,
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        assert response.headers["X-Request-ID"]
        return json.load(response)


def wait_ready() -> dict[str, object]:
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            return json_request("/health/ready")
        except (OSError, urllib.error.HTTPError):
            time.sleep(2)
    raise RuntimeError("API readiness timeout")


def main() -> int:
    readiness = wait_ready()
    assert readiness["ok"] is True
    assert readiness["checks"]["feature_source"] == {"ok": True, "source": "postgres"}

    assert json_request("/api/v1/freight/summary")["data_pack"] == "dev-mini"
    hazards = json_request("/api/v1/hazards")
    assert any(item["id"].startswith("dev-mini:noaa:") for item in hazards)
    impacts = json_request("/api/v1/impacts")
    assert any(item["impact_version"] == "intersects-v1" for item in impacts)
    prediction = json_request(
        "/api/v1/risk/predict",
        {
            "data_pack": "dev-mini",
            "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            "impact_version": "intersects-v1",
        },
    )
    assert prediction["edge_risks"]

    route = json_request(
        "/api/v1/routes/compare",
        {
            "data_pack": "dev-mini",
            "origin_node_id": "1",
            "destination_node_id": "6",
            "risk_context": {
                "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
                "impact_version": "intersects-v1",
                "risk_lambda": 2,
            },
        },
    )
    assert route["shortest"]["edge_ids"] == ["101", "103", "105"]
    assert route["safest"]["edge_ids"] == ["107", "109", "111"]
    frontend = os.getenv("FRONTEND_ORIGIN") or "http://127.0.0.1:" + os.getenv("FRONTEND_PORT", "8080")
    with urllib.request.urlopen(frontend + "/", timeout=5) as response:
        assert "Freight Disruption Radar" in response.read().decode("utf-8")
    with urllib.request.urlopen(frontend + "/map.html", timeout=5) as response:
        assert response.status == 200
    with urllib.request.urlopen(frontend + "/scenario-simulator.html", timeout=5) as response:
        assert response.status == 200
    with urllib.request.urlopen(frontend + "/maplibre-gl.mjs", timeout=5) as response:
        assert response.headers["Content-Type"].startswith("application/javascript")
    print("Week 8 Compose MVP smoke test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
