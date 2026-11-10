from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from ml.features.builder import build_dataset
from ml.features.io import read_jsonl, write_observations
from ml.inference.explanations import explain_rows
from ml.inference.identity import batch_fingerprint
from ml.inference.service import EdgeRiskPrediction, RiskPredictionBatch
from ml.training.pipeline import _fit_bundle, load_artifact, save_artifact, sha256_file
from ml.training.week12 import (
    HOUSTON_GRAPH,
    HOUSTON_NETWORK,
    four_way_temporal_split,
    train_week12,
    validate_export,
)


def rows():
    from pathlib import Path

    source = (
        Path(__file__).resolve().parents[2]
        / "data/sample/dev-mini/ml/historical-source-v1.jsonl"
    )
    negative, positive = build_dataset(read_jsonl(source))[:2]
    result = []
    for index in range(12):
        event = datetime(2026, 10, 13, tzinfo=UTC) + timedelta(days=index)
        for label, template, edge in (
            ("negative", negative, "153007590000"),
            ("positive", positive, "153007590002"),
        ):
            result.append(template.model_copy(update={
                "observation_id": f"h{index}-{label}",
                "data_pack": "osm-houston-downtown",
                "hazard_id": f"osm-houston-downtown:test:h{index:02}",
                "edge_id": edge,
                "observation_time": event,
                "feature_cutoff_at": event,
                "freight_feature_at": event - timedelta(days=1),
                "event_month": event.month,
                "graph_version": HOUSTON_GRAPH,
                "network_release_id": HOUSTON_NETWORK,
                "source_release_ids": [11, 12],
            }))
    return result


def test_export_audit_and_four_way_split(tmp_path):
    observations = rows()
    dataset = tmp_path / "history.jsonl"
    write_observations(dataset, observations)
    manifest = {
        "data_pack": "osm-houston-downtown", "graph_version": HOUSTON_GRAPH,
        "network_release_id": HOUSTON_NETWORK, "dataset_sha256": sha256_file(dataset),
        "row_count": len(observations), "source": "synthetic test fixture",
        "provenance_kind": "external", "upstream_version": "test-only",
        "retrieved_at": "2026-11-10T00:00:00Z", "source_release_ids": [11, 12],
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert validate_export(dataset, manifest_path, observations) == manifest
    split = four_way_temporal_split(observations)
    assert len(split.train) + len(split.calibration) + len(split.validation) + len(split.test) == 24
    assert max(row.observation_time for row in split.validation) < min(
        row.observation_time for row in split.test
    )
    manifest["dataset_sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        validate_export(dataset, manifest_path, observations)


def test_week12_calibration_threshold_and_artifact_round_trip(tmp_path):
    observations = rows()
    result = train_week12(observations, dataset_sha256="a" * 64,
                          candidates=("logistic_regression",))
    assert result.winner.calibration_version == "platt-logit-v1"
    assert 0 <= result.winner.decision_threshold <= 1
    assert result.report()["test_metrics"]["f1"] is not None
    save_artifact(result.winner, tmp_path, dataset_sha256="a" * 64,
                  report=result.report())
    loaded, metadata = load_artifact(tmp_path)
    assert loaded.predict_probabilities(observations[:2]) == result.winner.predict_probabilities(
        observations[:2]
    )
    assert metadata["decision_threshold"] == result.winner.decision_threshold
    explanations = explain_rows(loaded, observations[:2])
    assert len(explanations) == 2
    assert explanations[0].output_scale == "log-odds"


def test_xgboost_tree_shap_is_on_raw_margin():
    pytest.importorskip("xgboost")
    from xgboost import DMatrix

    observations = rows()
    bundle = _fit_bundle("xgboost", observations[:12], "a" * 64)
    explanation = explain_rows(bundle, observations[12:13])[0]
    matrix = bundle.preprocessor.transform(observations[12:13])
    margin = bundle.estimator.get_booster().predict(
        DMatrix(matrix, feature_names=list(bundle.preprocessor.output_names)), output_margin=True
    )[0]
    assert explanation.output_scale == "raw-margin"
    assert explanation.base_value + sum(
        float(item["contribution"]) for item in explanation.factors
    ) == pytest.approx(float(margin), abs=1e-5)


def test_random_forest_tree_shap_is_on_probability_scale():
    pytest.importorskip("shap")
    observations = rows()
    bundle = _fit_bundle("random_forest", observations[:12], "a" * 64)
    explanation = explain_rows(bundle, observations[12:13])[0]
    raw_probability = bundle.estimator.predict_proba(
        bundle.preprocessor.transform(observations[12:13])
    )[0, 1]
    assert explanation.output_scale == "probability"
    assert explanation.base_value + sum(
        float(item["contribution"]) for item in explanation.factors
    ) == pytest.approx(float(raw_probability), abs=1e-5)


def test_batch_fingerprint_matches_captured_order():
    stamp = datetime(2026, 11, 10, tzinfo=UTC)
    common = dict(hazard_id="h", data_pack="osm-houston-downtown", graph_version=HOUSTON_GRAPH,
                  impact_version="v1", feature_schema_version="risk-features-v1",
                  model_version="m", predicted_at=stamp)
    left = RiskPredictionBatch(**common, edge_risks=[
        EdgeRiskPrediction(edge_id="2", probability=0.3),
        EdgeRiskPrediction(edge_id="1", probability=0.2),
    ])
    right = RiskPredictionBatch(**common, edge_risks=list(reversed(left.edge_risks)))
    assert batch_fingerprint(left) == batch_fingerprint(right)


def test_week12_cli_links_artifact_to_heldout_export(tmp_path, monkeypatch):
    from backend.app.risk import build_risk_service
    from ml.cli import main
    from ml.training.pipeline import load_artifact

    dataset = tmp_path / "history.jsonl"
    observations = rows()
    write_observations(dataset, observations)
    manifest = {
        "data_pack": "osm-houston-downtown", "graph_version": HOUSTON_GRAPH,
        "network_release_id": HOUSTON_NETWORK, "dataset_sha256": sha256_file(dataset),
        "row_count": len(observations), "source": "synthetic integration fixture",
        "provenance_kind": "external", "upstream_version": "test-only",
        "retrieved_at": "2026-11-10T00:00:00Z", "source_release_ids": [11, 12],
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    artifact_dir = tmp_path / "artifact"
    feature_path = tmp_path / "heldout.json"
    report_path = tmp_path / "report.json"
    assert main([
        "week12-final", "--dataset", str(dataset), "--manifest", str(manifest_path),
        "--artifact-dir", str(artifact_dir), "--features-output", str(feature_path),
        "--report", str(report_path),
    ]) == 0
    bundle, metadata = load_artifact(artifact_dir)
    assert metadata["report"]["heldout_features_sha256"] == sha256_file(feature_path)
    monkeypatch.setenv("RISK_ARTIFACT_DIR", str(artifact_dir))
    monkeypatch.setenv("RISK_FEATURE_SOURCE", "json")
    monkeypatch.setenv("RISK_FEATURES_PATH", str(feature_path))
    monkeypatch.setenv("RISK_PREDICTION_STORE", "postgres")
    monkeypatch.setenv("DATABASE_URL", "postgresql://freight@127.0.0.1:55412/postgres")
    monkeypatch.setenv("RISK_MODEL_VERSION", bundle.model_version)
    with patch("ml.inference.store.PredictionStore") as store_class:
        service = build_risk_service()
        assert hasattr(service, "bundle")
        prediction = service.predict(
            data_pack="osm-houston-downtown",
            hazard_id="osm-houston-downtown:test:h11",
            graph_version=HOUSTON_GRAPH, impact_version="intersects-v1",
        )
        store_class.return_value.record.assert_called_once()
    assert {edge.edge_id for edge in prediction.edge_risks} == {
        "153007590000", "153007590002"
    }
    feature_path.write_text(feature_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert not hasattr(build_risk_service(), "bundle")
