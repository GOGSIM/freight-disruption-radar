"""Immutable PostgreSQL registry for a captured prediction and its model explanation."""

from __future__ import annotations

import re
from typing import Any

from ml.features.schema import RiskFeatureVector
from ml.inference.explanations import RawExplanation
from ml.inference.service import RiskPredictionBatch

SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class PredictionStore:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.query_observer = None

    def _execute(self, connection, query, params):
        if self.query_observer is not None:
            self.query_observer(query)
        return connection.execute(query, params)

    def record(
        self,
        batch: RiskPredictionBatch,
        rows: list[RiskFeatureVector],
        explanations: list[RawExplanation],
        metadata: dict[str, Any],
        artifact_uri: str,
        fingerprint: str,
    ) -> None:
        from psycopg import connect
        from psycopg.rows import dict_row
        from psycopg.types.json import Jsonb

        if not SHA256.fullmatch(fingerprint):
            raise ValueError("invalid prediction fingerprint")
        by_edge = {row.edge_id: row for row in rows}
        by_explanation = {item.edge_id: item for item in explanations}
        if (
            set(by_edge) != {item.edge_id for item in batch.edge_risks}
            or set(by_edge) != set(by_explanation)
        ):
            raise ValueError("prediction, feature and explanation edge sets differ")
        with connect(self.database_url, row_factory=dict_row) as connection:
            with connection.transaction():
                self._execute(connection,
                    """INSERT INTO ml.models
                       (model_version, model_name, feature_schema_version, artifact_sha256,
                        artifact_uri, calibration_version, decision_threshold, metadata)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                    (batch.model_version, metadata["model_name"], batch.feature_schema_version,
                     metadata["artifact_sha256"], artifact_uri, metadata.get("calibration_version"),
                     metadata.get("decision_threshold"), Jsonb(metadata)),
                )
                existing = self._execute(connection,
                    """SELECT artifact_sha256, calibration_version
                       FROM ml.models WHERE model_version=%s""",
                    (batch.model_version,),
                ).fetchone()
                if existing != {"artifact_sha256": metadata["artifact_sha256"],
                                "calibration_version": metadata.get("calibration_version")}:
                    raise ValueError("registered model version conflicts with the trusted artifact")
                report = metadata.get("report") or {}
                self._execute(connection,
                    """INSERT INTO ml.model_runs
                       (model_version, dataset_sha256, split_manifest, metrics)
                       VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                    (batch.model_version, metadata["dataset_sha256"],
                     Jsonb(report.get("split", {})), Jsonb(report.get("test_metrics", {}))),
                )
                run = self._execute(connection,
                    "SELECT dataset_sha256 FROM ml.model_runs WHERE model_version=%s",
                    (batch.model_version,),
                ).fetchone()
                if run["dataset_sha256"] != metadata["dataset_sha256"]:
                    raise ValueError("registered model run has a different dataset")
                self._execute(connection,
                    """INSERT INTO ml.prediction_batches
                       (batch_fingerprint, model_version, data_pack, graph_version, hazard_id,
                        impact_version, feature_schema_version, predicted_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                    (fingerprint, batch.model_version, batch.data_pack, batch.graph_version,
                     batch.hazard_id, batch.impact_version, batch.feature_schema_version,
                     batch.predicted_at),
                )
                saved_batch = self._execute(connection,
                    """SELECT model_version, data_pack, graph_version, hazard_id,
                              impact_version, feature_schema_version, predicted_at
                       FROM ml.prediction_batches WHERE batch_fingerprint=%s""",
                    (fingerprint,),
                ).fetchone()
                if saved_batch != {
                    "model_version": batch.model_version, "data_pack": batch.data_pack,
                    "graph_version": batch.graph_version, "hazard_id": batch.hazard_id,
                    "impact_version": batch.impact_version,
                    "feature_schema_version": batch.feature_schema_version,
                    "predicted_at": batch.predicted_at,
                }:
                    raise ValueError("captured batch identity conflicts with registry")
                for prediction in batch.edge_risks:
                    row = by_edge[prediction.edge_id]
                    self._execute(connection,
                        """INSERT INTO ml.risk_predictions
                           (batch_fingerprint, edge_id, probability, network_release_id,
                            source_release_ids, feature_cutoff_at)
                           VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                        (fingerprint, int(prediction.edge_id), prediction.probability,
                         row.network_release_id, row.source_release_ids, row.feature_cutoff_at),
                    )
                    saved_prediction = self._execute(connection,
                        """SELECT probability, network_release_id, source_release_ids,
                                  feature_cutoff_at FROM ml.risk_predictions
                           WHERE batch_fingerprint=%s AND edge_id=%s""",
                        (fingerprint, int(prediction.edge_id)),
                    ).fetchone()
                    if saved_prediction != {
                        "probability": prediction.probability,
                        "network_release_id": row.network_release_id,
                        "source_release_ids": row.source_release_ids,
                        "feature_cutoff_at": row.feature_cutoff_at,
                    }:
                        raise ValueError("captured edge lineage conflicts with registry")
                    explanation = by_explanation[prediction.edge_id]
                    expected_factors = [
                        {
                            "rank": rank,
                            "feature": factor["feature"],
                            "feature_value": factor["feature_value"],
                            "contribution": factor["contribution"],
                            "base_value": explanation.base_value,
                            "method": explanation.method,
                            "output_scale": explanation.output_scale,
                        }
                        for rank, factor in enumerate(explanation.factors)
                    ]
                    factors_sql = """SELECT rank, feature, feature_value, contribution,
                                            base_value, method, output_scale
                                     FROM ml.prediction_explanations
                                     WHERE batch_fingerprint=%s AND edge_id=%s ORDER BY rank"""
                    factors_key = (fingerprint, int(prediction.edge_id))
                    existing_factors = self._execute(
                        connection, factors_sql, factors_key
                    ).fetchall()
                    if existing_factors and existing_factors != expected_factors:
                        raise ValueError("captured explanation conflicts with registry")
                    for expected_factor in expected_factors:
                        self._execute(connection,
                            """INSERT INTO ml.prediction_explanations
                               (batch_fingerprint, edge_id, rank, feature, feature_value,
                                contribution, base_value, method, output_scale)
                               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                            (fingerprint, int(prediction.edge_id),
                             *expected_factor.values()),
                        )
                    saved_factors = self._execute(connection, factors_sql, factors_key).fetchall()
                    if saved_factors != expected_factors:
                        raise ValueError("captured explanation conflicts with registry")

    def explanation(self, fingerprint: str, edge_id: str) -> dict[str, Any] | None:
        from psycopg import connect
        from psycopg.rows import dict_row

        if (
            not SHA256.fullmatch(fingerprint)
            or len(edge_id.removeprefix("-")) > 19
            or not re.fullmatch(r"(?:0|-[1-9][0-9]*|[1-9][0-9]*)", edge_id)
            or not -(2**63) <= int(edge_id) <= 2**63 - 1
        ):
            return None
        with connect(self.database_url, row_factory=dict_row) as connection:
            prediction = self._execute(connection,
                """SELECT b.batch_fingerprint, b.model_version, b.data_pack, b.graph_version,
                          b.hazard_id, b.impact_version, b.feature_schema_version,
                          b.predicted_at, m.calibration_version, p.edge_id, p.probability,
                          p.network_release_id, p.source_release_ids, p.feature_cutoff_at
                   FROM ml.risk_predictions p
                   JOIN ml.prediction_batches b USING (batch_fingerprint)
                   JOIN ml.models m USING (model_version)
                   WHERE p.batch_fingerprint=%s AND p.edge_id=%s""",
                (fingerprint, int(edge_id)),
            ).fetchone()
            if prediction is None:
                return None
            factors = self._execute(connection,
                """SELECT rank, feature, feature_value, contribution, base_value,
                          method, output_scale
                   FROM ml.prediction_explanations
                   WHERE batch_fingerprint=%s AND edge_id=%s ORDER BY rank""",
                (fingerprint, int(edge_id)),
            ).fetchall()
        if not factors:
            raise ValueError("stored prediction has no explanation")
        prediction["edge_id"] = str(prediction["edge_id"])
        prediction["method"] = factors[0]["method"]
        prediction["output_scale"] = factors[0]["output_scale"]
        prediction["base_value"] = factors[0]["base_value"]
        prediction["top_features"] = [
            {key: row[key] for key in ("feature", "feature_value", "contribution")}
            for row in factors[:5]
        ]
        return prediction
