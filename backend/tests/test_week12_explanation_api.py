from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.app.api.v1.router import risk_explanation
from ml.inference.service import RiskServiceUnavailable

FINGERPRINT = "a" * 64


class SavedService:
    def __init__(self):
        self.reads = 0

    def predict(self, **_kwargs):
        raise AssertionError("reading an explanation must not rerun prediction")

    def explain(self, fingerprint, edge_id):
        self.reads += 1
        if (fingerprint, edge_id) != (FINGERPRINT, "153007590000"):
            return None
        return {
            "batch_fingerprint": fingerprint, "edge_id": edge_id,
            "data_pack": "osm-houston-downtown",
            "graph_version": "osm-houston-downtown-20261012",
            "network_release_id": 2026101201, "hazard_id": "osm-houston-downtown:test:h01",
            "impact_version": "intersects-v1", "feature_schema_version": "risk-features-v1",
            "model_version": "model-w12", "calibration_version": "platt-logit-v1",
            "predicted_at": "2026-11-10T00:00:00Z", "feature_cutoff_at": "2026-11-09T00:00:00Z",
            "source_release_ids": [11, 12], "probability": 0.4, "method": "tree-shap",
            "output_scale": "raw-margin", "base_value": -0.2,
            "top_features": [{"feature": "hazard_severity", "feature_value": 0.8,
                              "contribution": 0.3}],
        }


def test_explanation_reads_captured_batch_without_inference():
    service = SavedService()
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(risk_service=service)))
    response = risk_explanation(FINGERPRINT, "153007590000", request)
    assert response.batch_fingerprint == FINGERPRINT
    assert response.output_scale == "raw-margin"
    assert service.reads == 1
    with pytest.raises(HTTPException) as missing:
        risk_explanation(FINGERPRINT, "1530075900000", request)
    assert missing.value.status_code == 404
    with pytest.raises(HTTPException) as invalid:
        risk_explanation("not-a-hash", "1", request)
    assert invalid.value.status_code == 422
    for edge_id in ("9" * 5000, "-" + "9" * 5000, "9223372036854775808"):
        with pytest.raises(HTTPException) as invalid_edge:
            risk_explanation(FINGERPRINT, edge_id, request)
        assert invalid_edge.value.status_code == 422
    assert service.reads == 2


def test_explanation_unavailable_is_explicit():
    class Offline:
        def explain(self, _fingerprint, _edge_id):
            raise RiskServiceUnavailable("registry offline")

    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(risk_service=Offline())))
    with pytest.raises(HTTPException) as unavailable:
        risk_explanation(FINGERPRINT, "1", request)
    assert unavailable.value.status_code == 503
