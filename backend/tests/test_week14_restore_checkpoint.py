"""A restored checkpoint must be read from storage, never recomputed."""

from __future__ import annotations

import json

import pytest

from scripts import verify_week14_restore


def test_restore_verification_reads_saved_results_without_inference(tmp_path, monkeypatch):
    checkpoint = {
        "format": "week14-restore-v1", "identity": {"artifact_sha256": "known"},
        "fingerprint": "a" * 64, "edge_id": "101",
        "scenario_id": "scenario", "result_id": "result",
        "baseline": {"graph_version": "dev-mini-v1", "shortest": {"edge_ids": ["101"]}},
        "stored": {"response": {
            "graph_version": "dev-mini-v1", "risk_version": "model-v1",
            "shortest": {"edge_ids": ["107"]}, "safest": {"status": "ok"},
        }},
        "explanation": {"edge_id": "101", "probability": 0.5},
        "database": {
            "alembic_revision": "head", "saved_scenario_results": 1,
            "batch": ["model-v1", "dev-mini", "dev-mini-v1",
                      verify_week14_restore.HAZARD, verify_week14_restore.IMPACT_VERSION],
            "model": ["known", None],
        },
    }
    path = tmp_path / "checkpoint.json"
    path.write_text(json.dumps(checkpoint), encoding="utf-8")
    monkeypatch.setattr(verify_week14_restore, "wait_ready", lambda: None)
    monkeypatch.setattr(
        verify_week14_restore, "identity", lambda: {"artifact_sha256": "known"},
    )
    monkeypatch.setattr(
        verify_week14_restore, "database_state", lambda *_args: checkpoint["database"],
    )
    seen = []

    def read_only_request(endpoint, payload=None):
        seen.append((endpoint, payload))
        assert "/risk/predict" not in endpoint
        if endpoint.endswith("/routes/compare"):
            return checkpoint["baseline"], {}
        if "/risk/explanations/" in endpoint:
            return checkpoint["explanation"], {}
        return checkpoint["stored"], {}

    monkeypatch.setattr(verify_week14_restore, "request", read_only_request)
    verify_week14_restore.verify(path)
    assert len(seen) == 3
    assert all(payload is None or endpoint.endswith("/routes/compare")
               for endpoint, payload in seen)

    checkpoint["identity"] = {"artifact_sha256": "changed"}
    path.write_text(json.dumps(checkpoint), encoding="utf-8")
    with pytest.raises(AssertionError, match="source files or model artifact changed"):
        verify_week14_restore.verify(path)

    checkpoint["identity"] = {"artifact_sha256": "known"}
    checkpoint["database"]["model"][0] = "different"
    path.write_text(json.dumps(checkpoint), encoding="utf-8")
    with pytest.raises(AssertionError, match="registered model checksum"):
        verify_week14_restore.verify(path)
