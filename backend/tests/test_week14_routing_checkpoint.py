"""Real API/native checkpoint consumer; storage/prediction/explanation doubles only.

The separate CI restore job executes this protocol with real PostGIS and artifact.
"""

import json

import pytest

from backend.tests.test_scenario_workspace_integration import scenario_client as scenario_client
from ml.inference.service import EdgeRiskPrediction
from scripts import verify_week14_routing as verifier


def test_checkpoint_reads_captured_ml_pairs_without_reinference(
    scenario_client, monkeypatch, tmp_path
):
    client = scenario_client
    service = client.app.state.risk_service
    original = service.predict
    batches = {}

    def predict(**context):
        from ml.inference.identity import batch_fingerprint

        batch = original(**context)
        batch.edge_risks = [
            EdgeRiskPrediction(
                edge_id=str(edge), probability=0.9 if edge in (101, 103, 105) else 0.1
            )
            for edge in (101, 103, 105, 107, 109, 111)
        ]
        batches[batch_fingerprint(batch)] = batch
        return batch

    def explain(fingerprint, edge_id):
        batch = batches[fingerprint]
        return dict(
            batch_fingerprint=fingerprint,
            edge_id=edge_id,
            data_pack=batch.data_pack,
            graph_version=batch.graph_version,
            network_release_id=1,
            hazard_id=batch.hazard_id,
            impact_version=batch.impact_version,
            feature_schema_version=batch.feature_schema_version,
            model_version=batch.model_version,
            calibration_version=None,
            predicted_at=batch.predicted_at,
            feature_cutoff_at="2026-09-01T00:00:00Z",
            source_release_ids=[1],
            probability=next(p.probability for p in batch.edge_risks if p.edge_id == edge_id),
            method="linear-shap",
            output_scale="log-odds",
            base_value=0,
            top_features=[dict(feature="synthetic-test-only", feature_value=1, contribution=0.1)],
        )

    service.explain = explain
    monkeypatch.setattr(service, "predict", predict)

    def call(path, payload=None):
        result = client.request(
            "GET" if payload is None else "POST",
            path,
            json=payload,
            headers={"X-Request-ID": "week14-routing"},
        )
        return result.status_code, result.json(), dict(result.headers)

    monkeypatch.setattr(verifier, "call", call)
    monkeypatch.setattr(verifier, "ready", lambda: None)
    monkeypatch.setattr(verifier, "identity", lambda: {"sha256": "test-double"})
    monkeypatch.setattr(verifier, "database_counts", lambda: [len(batches)])
    path = tmp_path / "routing.json"
    verifier.capture(path)
    checkpoint = path.read_text()

    def no_prediction(**context):
        raise AssertionError("restore verification must never rerun inference")

    monkeypatch.setattr(service, "predict", no_prediction)
    verifier.verify(path)
    assert path.read_text() == checkpoint
    # A corrupted backup and server can agree with each other; the road reference must win.
    forged = json.loads(checkpoint)
    item = forged["records"][0]
    branch = item["stored"]["response"]["baseline"]
    for segment in branch["segments"]["shortest"]:
        segment["geometry"]["coordinates"] = [[0, 0], [0, 0]]
    branch["comparison"]["shortest"]["geometry"]["coordinates"] = [[0, 0]] * (
        len(branch["segments"]["shortest"]) + 1
    )
    result_url = f"/api/v1/scenarios/{item['scenario_id']}/results/{item['result_id']}"

    def forged_response(url, payload=None):
        if url == result_url:
            return 200, item["stored"], {}
        return call(url, payload)

    path.write_text(json.dumps(forged))
    with monkeypatch.context() as altered:
        altered.setattr(verifier, "call", forged_response)
        with pytest.raises(ValueError, match="geometry differs from directed road shape"):
            verifier.verify(path)

    # A foreign model/native/graph checkpoint must fail before accepting saved geometry.
    changed = json.loads(checkpoint)
    changed["identity"] = {"sha256": "foreign"}
    path.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="identity changed"):
        verifier.verify(path)
    changed = json.loads(checkpoint)
    changed["records"][0]["stored"]["response"]["context"]["graph_version"] = "foreign"
    path.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="saved diagnostic pair changed"):
        verifier.verify(path)
