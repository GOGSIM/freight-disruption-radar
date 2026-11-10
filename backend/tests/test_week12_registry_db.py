"""Persisted W12 batch identity and immutability on a migrated disposable database."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from backend.app.settings import psycopg_database_url
from ml.features.schema import RiskFeatureVector
from ml.inference.explanations import RawExplanation
from ml.inference.identity import batch_fingerprint
from ml.inference.service import EdgeRiskPrediction, RiskPredictionBatch
from ml.inference.store import PredictionStore

pytestmark = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="PostgreSQL required")


def test_registry_saves_exact_batch_and_rejects_mutation():
    import psycopg

    from ml.inference.service import JsonFeatureRepository

    row = JsonFeatureRepository(
        "data/sample/dev-mini/ml/risk-features-v1.json"
    ).features_for(
        data_pack="dev-mini",
        hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
        graph_version="dev-mini-v1",
        impact_version="intersects-v1",
    )[0]
    assert isinstance(row, RiskFeatureVector)
    model_version = "registry-test-" + uuid4().hex
    batch = RiskPredictionBatch(
        data_pack=row.data_pack, hazard_id=row.hazard_id,
        graph_version=row.graph_version, impact_version=row.impact_version,
        feature_schema_version=row.feature_schema_version, model_version=model_version,
        predicted_at=datetime.now(UTC),
        edge_risks=[EdgeRiskPrediction(edge_id=row.edge_id, probability=0.42)],
    )
    fingerprint = batch_fingerprint(batch)
    explanation = RawExplanation(
        row.edge_id, "linear-shap", "log-odds", -0.1,
        [{"feature": "hazard_severity", "feature_value": row.hazard_severity,
          "contribution": 0.3}],
    )
    metadata = {
        "model_name": "logistic_regression", "artifact_sha256": "a" * 64,
        "dataset_sha256": "b" * 64, "report": {"split": {}, "test_metrics": {}},
    }
    database_url = psycopg_database_url()
    assert database_url is not None
    store = PredictionStore(database_url)
    store.record(batch, [row], [explanation], metadata, "/test/artifact", fingerprint)
    store.record(batch, [row], [explanation], metadata, "/test/artifact", fingerprint)
    saved = store.explanation(fingerprint, row.edge_id)
    assert saved is not None
    assert saved["probability"] == 0.42
    assert saved["source_release_ids"] == row.source_release_ids
    assert saved["top_features"][0]["feature"] == "hazard_severity"
    assert store.explanation(fingerprint, "999999") is None
    assert store.explanation(fingerprint, "9" * 5000) is None
    original_factor = explanation.factors[0]
    changed_factors = [
        [{**original_factor, "feature_value": 0.123}],
        [{**original_factor, "contribution": 0.4}],
        [original_factor, {"feature": "extra", "feature_value": 1.0,
                           "contribution": 0.1}],
        [],
    ]
    conflicting_explanations = [
        RawExplanation(row.edge_id, explanation.method, explanation.output_scale,
                       explanation.base_value, factors)
        for factors in changed_factors
    ] + [
        RawExplanation(row.edge_id, "tree-shap", explanation.output_scale,
                       explanation.base_value, explanation.factors),
        RawExplanation(row.edge_id, explanation.method, "raw-margin",
                       explanation.base_value, explanation.factors),
        RawExplanation(row.edge_id, explanation.method, explanation.output_scale,
                       -0.2, explanation.factors),
    ]
    for conflicting in conflicting_explanations:
        with pytest.raises(ValueError, match="captured explanation conflicts"):
            store.record(batch, [row], [conflicting], metadata, "/test/artifact", fingerprint)
        with psycopg.connect(database_url) as connection:
            persisted = connection.execute(
                """SELECT rank, feature, feature_value, contribution, base_value,
                          method, output_scale FROM ml.prediction_explanations
                   WHERE batch_fingerprint=%s AND edge_id=%s ORDER BY rank""",
                (fingerprint, int(row.edge_id)),
            ).fetchall()
        assert persisted == [
            (0, original_factor["feature"], original_factor["feature_value"],
             original_factor["contribution"], explanation.base_value,
             explanation.method, explanation.output_scale)
        ]
    with psycopg.connect(database_url) as connection:
        with pytest.raises(psycopg.Error):
            connection.execute(
                "UPDATE ml.risk_predictions SET probability=0.9 "
                "WHERE batch_fingerprint=%s AND edge_id=%s",
                (fingerprint, int(row.edge_id)),
            )
