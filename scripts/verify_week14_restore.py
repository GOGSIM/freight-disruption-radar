"""Capture and verify the same persisted API/ML state across a clean DB restore.

Run `capture` in the source API container before pg_dump and `verify` in the
target API container after pg_restore. Verification never invokes inference.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from ml.training.pipeline import METADATA_FILENAME, MODEL_FILENAME, sha256_file

API = "http://127.0.0.1:8000"
HAZARD = "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD"
IMPACT_VERSION = "intersects-v1"
ROUTE = {"data_pack": "dev-mini", "origin_node_id": "1", "destination_node_id": "6"}
RISK_CONTEXT = {"hazard_id": HAZARD, "impact_version": IMPACT_VERSION, "risk_lambda": 2}


def request(path: str, payload: dict | None = None) -> tuple[dict, dict]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        API + path, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.load(response), {key.lower(): value for key, value in response.headers.items()}


def wait_ready() -> None:
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            ready, _ = request("/health/ready")
            if ready["ok"] is True:
                return
        except (OSError, urllib.error.HTTPError):
            pass
        time.sleep(2)
    raise RuntimeError("restored API did not become ready")


def identity() -> dict:
    artifact_dir = Path(os.environ["RISK_ARTIFACT_DIR"])
    return {
        "artifact_sha256": sha256_file(artifact_dir / MODEL_FILENAME),
        "metadata_sha256": sha256_file(artifact_dir / METADATA_FILENAME),
        "manifest_sha256": sha256_file("data/sample/dev-mini/manifest.yaml"),
        "road_edges_sha256": sha256_file("data/sample/dev-mini/road_edges.csv"),
    }


def database_state(fingerprint: str, scenario_id: str, result_id: str) -> dict:
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        revision = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        batch = connection.execute(
            """SELECT model_version, data_pack, graph_version, hazard_id, impact_version
               FROM ml.prediction_batches WHERE batch_fingerprint=%s""", (fingerprint,),
        ).fetchone()
        model = connection.execute(
            "SELECT artifact_sha256, calibration_version FROM ml.models WHERE model_version=%s",
            (batch[0],),
        ).fetchone() if batch else None
        predictions = connection.execute(
            "SELECT edge_id, probability, network_release_id, source_release_ids "
            "FROM ml.risk_predictions WHERE batch_fingerprint=%s ORDER BY edge_id",
            (fingerprint,),
        ).fetchall()
        explanations = connection.execute(
            "SELECT edge_id, rank, feature, contribution FROM ml.prediction_explanations "
            "WHERE batch_fingerprint=%s ORDER BY edge_id, rank", (fingerprint,),
        ).fetchall()
        stored = connection.execute(
            "SELECT count(*) FROM analytics.scenario_results WHERE id=%s AND scenario_id=%s",
            (result_id, scenario_id),
        ).fetchone()
    assert revision and batch and model and predictions and explanations
    assert stored == (1,)
    return {
        "alembic_revision": revision[0], "batch": list(batch), "model": list(model),
        "predictions": [list(row) for row in predictions],
        "explanations": [list(row) for row in explanations],
        "saved_scenario_results": stored[0],
    }


def require_model_lineage(state: dict, files: dict, route: dict) -> None:
    assert state["model"][0] == files["artifact_sha256"], (
        "registered model checksum does not match the loaded artifact"
    )
    assert state["batch"][0] == route["risk_version"], (
        "saved route and prediction use different models"
    )
    assert state["batch"][2:] == [route["graph_version"], HAZARD, IMPACT_VERSION], (
        "saved route and prediction use different graph or hazard context"
    )


def capture(path: Path) -> None:
    wait_ready()
    baseline, _ = request("/api/v1/routes/compare", ROUTE)
    resolved, _ = request("/api/v1/scenarios/resolve-edges", {
        "data_pack": "dev-mini", "graph_version": baseline["graph_version"],
        "edge_ids": ["101"],
    })
    created, _ = request("/api/v1/scenarios", {
        "name": "W14 restore checkpoint",
        **{key: resolved[key] for key in
           ("data_pack", "graph_version", "network_release_id")},
        "overrides": [{"edge_id": "101", "blocked": True}],
    })
    scenario_id = created["id"]
    scenario, headers = request("/api/v1/routes/compare", {
        **ROUTE, "scenario_id": scenario_id, "risk_context": RISK_CONTEXT,
    })
    assert scenario["safest"]["status"] == "ok"
    assert "101" not in scenario["shortest"]["edge_ids"]
    assert "101" not in scenario["safest"]["edge_ids"]
    result_id = headers["x-scenario-result-id"]
    stored, _ = request(f"/api/v1/scenarios/{scenario_id}/results/{result_id}")
    assert stored["response"] == scenario
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        row = connection.execute(
            """SELECT batch_fingerprint FROM ml.prediction_batches
               WHERE hazard_id=%s AND model_version=%s AND graph_version=%s
                 AND impact_version=%s ORDER BY predicted_at DESC LIMIT 1""",
            (HAZARD, scenario["risk_version"], scenario["graph_version"], IMPACT_VERSION),
        ).fetchone()
        assert row is not None
        fingerprint = row[0]
        predicted_edge = connection.execute(
            """SELECT edge_id FROM ml.risk_predictions WHERE batch_fingerprint=%s
               ORDER BY edge_id LIMIT 1""", (fingerprint,),
        ).fetchone()
    assert predicted_edge is not None
    edge_id = str(predicted_edge[0])
    explanation, _ = request(f"/api/v1/risk/explanations/{fingerprint}/{edge_id}")
    files = identity()
    state = database_state(fingerprint, scenario_id, result_id)
    require_model_lineage(state, files, scenario)
    snapshot = {
        "format": "week14-restore-v1", "identity": files,
        "fingerprint": fingerprint, "edge_id": edge_id,
        "scenario_id": scenario_id, "result_id": result_id,
        "baseline": baseline, "stored": stored, "explanation": explanation,
        "database": state,
    }
    path.write_text(json.dumps(snapshot, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"captured W14 checkpoint: {fingerprint}")


def verify(path: Path) -> None:
    wait_ready()
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    assert snapshot["format"] == "week14-restore-v1"
    files = identity()
    assert files == snapshot["identity"], "source files or model artifact changed"
    state = database_state(
        snapshot["fingerprint"], snapshot["scenario_id"], snapshot["result_id"],
    )
    assert state == snapshot["database"], "persisted database state changed after restore"
    require_model_lineage(state, files, snapshot["stored"]["response"])
    baseline, _ = request("/api/v1/routes/compare", ROUTE)
    assert baseline == snapshot["baseline"], "baseline route changed after restore"
    stored, _ = request(
        f"/api/v1/scenarios/{snapshot['scenario_id']}/results/{snapshot['result_id']}"
    )
    assert stored == snapshot["stored"], "saved scenario result changed after restore"
    explanation, _ = request(
        f"/api/v1/risk/explanations/{snapshot['fingerprint']}/{snapshot['edge_id']}"
    )
    assert explanation == snapshot["explanation"], "saved explanation changed after restore"
    print(f"clean W14 restore verified: {snapshot['fingerprint']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("capture", "verify"))
    parser.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    (capture if args.action == "capture" else verify)(args.checkpoint)


if __name__ == "__main__":
    main()
