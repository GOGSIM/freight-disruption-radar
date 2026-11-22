"""Start Compose and verify the W15 dev-mini and real-source EU demo."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from scripts.week15_sources import FILES, RAW_DIR, ROOT, acquire

PROJECT = "freight-w15-demo"
REPORT = ROOT / "data/processed/w15-rehearsal.json"
HAZARD = "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD"


def compose(*args: str, capture: bool = False) -> str:
    result = subprocess.run(
        ["docker", "compose", "-p", PROJECT, *args], cwd=ROOT, check=True, text=True,
        stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout.strip() if capture else ""


def port(service: str, internal: str) -> str:
    return compose("port", service, internal, capture=True).rsplit(":", 1)[-1]


def request(base: str, path: str, payload: dict | None = None) -> tuple[int, dict, dict]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        base + path, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        response = urllib.request.urlopen(req, timeout=90)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        return response.status, json.load(response), {
            key.lower(): value for key, value in response.headers.items()
        }


def ready(base: str) -> None:
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            status, payload, _ = request(base, "/health/ready")
            if status == 200 and payload.get("ok") is True:
                return
        except (OSError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError("API did not become ready within 180 seconds")


def expect(base: str, path: str, code: int, description: str,
           payload: dict | None = None) -> tuple[dict, dict]:
    status, response, headers = request(base, path, payload)
    if status != code:
        raise RuntimeError(f"{description}: expected HTTP {code}, got {status}: {response}")
    return response, headers


def verify(api: str) -> dict[str, object]:
    base = api + "/api/v1"
    freight, _ = expect(base, "/freight/summary", 200, "dev-mini freight")
    assert freight["data_pack"] == "dev-mini"
    prediction, _ = expect(base, "/risk/predict", 200, "dev-mini prediction", {
        "data_pack": "dev-mini", "hazard_id": HAZARD, "impact_version": "intersects-v1",
    })
    assert prediction["edge_risks"]
    route_request = {"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"}
    route, _ = expect(base, "/routes/compare", 200, "dev-mini route", {
        **route_request,
        "risk_context": {"hazard_id": HAZARD, "impact_version": "intersects-v1", "risk_lambda": 2},
    })
    assert route["shortest"]["edge_ids"] == ["101", "103", "105"]
    assert route["safest"]["edge_ids"] == ["107", "109", "111"]

    selected, _ = expect(base, "/scenarios/resolve-edges", 200, "scenario edge selection", {
        "data_pack": "dev-mini", "graph_version": "dev-mini-v1", "edge_ids": ["101"],
    })
    scenario, _ = expect(base, "/scenarios", 201, "scenario creation", {
        "name": "W15 blocked edge 101", "data_pack": selected["data_pack"],
        "graph_version": selected["graph_version"],
        "network_release_id": selected["network_release_id"],
        "overrides": [{"edge_id": "101", "blocked": True}],
    })
    changed, headers = expect(base, "/routes/compare", 200, "scenario route", {
        **route_request, "scenario_id": scenario["id"],
    })
    assert "101" not in changed["shortest"]["edge_ids"]
    result_id = headers.get("x-scenario-result-id")
    if not result_id:
        raise RuntimeError("scenario route did not return X-Scenario-Result-ID")
    saved, _ = expect(base, f"/scenarios/{scenario['id']}/results/{result_id}",
                      200, "saved scenario result")
    assert saved["status"] == "ok"
    saved_again, _ = expect(base, f"/scenarios/{scenario['id']}/results/{result_id}",
                            200, "immutable scenario result reread")
    if saved != saved_again or saved["response"] != changed or saved["id"] != result_id:
        raise RuntimeError("Saved scenario result changed during immutable reads")

    eu, _ = expect(base, "/international", 200, "EU analytics")
    assert eu["data_pack"] == "eu-nl-de-be-2024"
    assert eu["total_tonnage"] == 44000
    assert eu["monetary_value"] is None and eu["risk_available"] is False
    assert {row["code"]: row["tonnage"] for row in eu["commodities"]} == {
        "agriculture": 31000, "food": 13000,
    }
    assert eu["layers"]["zones"]["total"] == 2
    assert eu["layers"]["hazards"]["total"] == 3
    eu_route_request = {
        "data_pack": "eu-nl-de-be-2024",
        "origin": {"lat": 51.9400, "lon": 4.4350},
        "destination": {"lat": 50.1284144, "lon": 8.5905859},
    }
    eu_route, _ = expect(base, "/routes/compare", 200, "EU route", eu_route_request)
    assert eu_route["shortest"]["status"] == "ok"
    assert eu_route["shortest"]["edge_ids"]
    status, _, _ = request(base, "/routes/compare", {
        **eu_route_request,
        "risk_context": {"hazard_id": HAZARD, "impact_version": "intersects-v1", "risk_lambda": 2},
    })
    assert status == 503, f"EU risk inference must be unavailable, got HTTP {status}"
    return {
        "dev_mini": {"prediction_edges": len(prediction["edge_risks"]),
                     "model_version": prediction["model_version"],
                     "shortest_edges": route["shortest"]["edge_ids"],
                     "safest_edges": route["safest"]["edge_ids"],
                     "scenario_id": scenario["id"], "result_id": result_id},
        "eu": {"release_ids": eu["release_ids"], "tonnage": eu["total_tonnage"],
               "zones": eu["layers"]["zones"]["total"],
               "hazards": eu["layers"]["hazards"]["total"],
               "route_edges": len(eu_route["shortest"]["edge_ids"]),
               "risk_http_status": status},
    }


def main() -> int:
    global PROJECT, REPORT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use a local verified archive")
    parser.add_argument("--skip-build", action="store_true", help="Reuse existing images")
    parser.add_argument("--project", default=PROJECT, help="Isolated Compose project name")
    parser.add_argument("--report", type=Path, default=REPORT, help="Rehearsal JSON output")
    args = parser.parse_args()
    PROJECT, REPORT = args.project, args.report
    # A failed rerun must not leave an old success at the selected report path.
    REPORT.unlink(missing_ok=True)
    source = acquire(archive_path=args.archive)
    compose("up", "-d", *([] if args.skip_build else ["--build"]))
    api_port = port("api", "8000")
    frontend_port = port("frontend", "80")
    api = f"http://127.0.0.1:{api_port}"
    ready(api)
    existing_status, existing_eu, _ = request(api, "/api/v1/international")
    if existing_status not in (200, 409):
        raise RuntimeError(f"EU pre-load check returned unexpected HTTP {existing_status}")
    compose("exec", "-T", "api", "mkdir", "-p", "/tmp/w15-eu")
    for name in FILES:
        compose("cp", str(RAW_DIR / name), f"api:/tmp/w15-eu/{name}")
    compose("exec", "-T", "api", "python", "-m", "scripts.load_week15_eu")
    env = {**os.environ, "API_PORT": api_port, "FRONTEND_PORT": frontend_port}
    subprocess.run([sys.executable, "-m", "scripts.verify_compose_mvp"],
                   cwd=ROOT, env=env, check=True)
    result = verify(api)
    if existing_status == 200 and result["eu"]["release_ids"] != existing_eu["release_ids"]:
        raise RuntimeError("Repeated EU load changed published release IDs")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout
    report = {"status": "ok", "checked_at": datetime.now(UTC).isoformat(),
              "tracked_or_untracked_changes": bool(dirty),
              "commit": commit, "archive": source, "project": PROJECT,
              "api": api, "frontend": f"http://127.0.0.1:{frontend_port}", **result}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"W15 demo verified; report: {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
