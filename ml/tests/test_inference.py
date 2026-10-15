from __future__ import annotations

import unittest
from datetime import UTC, datetime
from pathlib import Path

from ml.features.schema import RiskFeatureVector
from ml.inference.service import (
    JsonFeatureRepository,
    RiskContextMismatch,
    RiskEntityNotFound,
    RiskFeaturesUnavailable,
    RiskModelService,
)

ROOT = Path(__file__).resolve().parents[2]
FEATURES = ROOT / "data" / "sample" / "dev-mini" / "ml" / "risk-features-v1.json"


class FakeBundle:
    model_version = "model-test-v1"
    feature_schema_version = "risk-features-v1"

    def predict_probabilities(self, rows: list[RiskFeatureVector]) -> list[float]:
        return [0.75 for _row in rows]


class BrokenBundle(FakeBundle):
    def predict_probabilities(self, rows: list[RiskFeatureVector]) -> list[float]:
        raise ValueError("non-finite probability")


class StaticRepository:
    def __init__(self, rows: list[RiskFeatureVector]) -> None:
        self.rows = rows

    def features_for(self, **_kwargs: object) -> list[RiskFeatureVector]:
        return self.rows


class RiskInferenceTests(unittest.TestCase):
    def service(self, repository: object) -> RiskModelService:
        return RiskModelService(
            FakeBundle(),  # type: ignore[arg-type]
            repository,  # type: ignore[arg-type]
            clock=lambda: datetime(2026, 10, 13, tzinfo=UTC),
        )

    def test_json_repository_scopes_features_by_pack_and_versions(self) -> None:
        service = self.service(JsonFeatureRepository(FEATURES))

        result = service.predict(
            data_pack="dev-mini",
            hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            graph_version="dev-mini-v1",
            impact_version="intersects-v1",
        )

        self.assertEqual(result.edge_risks[0].edge_id, "103")
        self.assertEqual(result.edge_risks[0].probability, 0.75)
        self.assertEqual(result.predicted_at, datetime(2026, 10, 13, tzinfo=UTC))

    def test_model_version_mismatch_is_explicit(self) -> None:
        service = self.service(JsonFeatureRepository(FEATURES))

        with self.assertRaisesRegex(RiskContextMismatch, "is not loaded"):
            service.predict(
                data_pack="dev-mini",
                hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
                graph_version="dev-mini-v1",
                impact_version="intersects-v1",
                model_version="wrong-model",
            )

    def test_impact_version_mismatch_is_explicit(self) -> None:
        service = self.service(JsonFeatureRepository(FEATURES))

        with self.assertRaisesRegex(RiskContextMismatch, "feature versions"):
            service.predict(
                data_pack="dev-mini",
                hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
                graph_version="dev-mini-v1",
                impact_version="wrong-impact",
            )

    def test_unknown_hazard_is_not_an_empty_success(self) -> None:
        service = self.service(JsonFeatureRepository(FEATURES))

        with self.assertRaisesRegex(RiskEntityNotFound, "unknown hazard"):
            service.predict(
                data_pack="dev-mini",
                hazard_id="dev-mini:noaa:unknown",
                graph_version="dev-mini-v1",
                impact_version="intersects-v1",
            )

    def test_known_hazard_without_calculation_is_unavailable(self) -> None:
        service = self.service(JsonFeatureRepository(FEATURES))

        with self.assertRaisesRegex(RiskFeaturesUnavailable, "has not started"):
            service.predict(
                data_pack="dev-mini",
                hazard_id="dev-mini:fema:DR-4700-TX",
                graph_version="dev-mini-v1",
                impact_version="intersects-v1",
            )

    def test_completed_empty_impact_set_returns_empty_batch(self) -> None:
        service = self.service(JsonFeatureRepository(FEATURES))

        result = service.predict(
            data_pack="dev-mini",
            hazard_id="dev-mini:gdacs:TC-2026-0001",
            graph_version="dev-mini-v1",
            impact_version="intersects-v1",
        )

        self.assertEqual(result.edge_risks, [])

    def test_duplicate_edge_predictions_are_rejected(self) -> None:
        row = JsonFeatureRepository(FEATURES).features_for(
            data_pack="dev-mini",
            hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            graph_version="dev-mini-v1",
            impact_version="intersects-v1",
        )[0]
        service = self.service(StaticRepository([row, row]))

        with self.assertRaisesRegex(RiskContextMismatch, "duplicate prediction edge"):
            service.predict(
                data_pack="dev-mini",
                hazard_id=row.hazard_id,
                graph_version=row.graph_version,
                impact_version=row.impact_version,
            )

    def test_repository_row_identity_mismatch_is_rejected(self) -> None:
        row = JsonFeatureRepository(FEATURES).features_for(
            data_pack="dev-mini",
            hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            graph_version="dev-mini-v1",
            impact_version="intersects-v1",
        )[0]
        mismatches = {
            "data_pack": "other-pack",
            "hazard_id": "dev-mini:noaa:other",
            "graph_version": "other-graph",
            "impact_version": "other-impact",
        }
        for field, value in mismatches.items():
            with self.subTest(field=field), self.assertRaisesRegex(
                RiskContextMismatch, "feature row context"
            ):
                self.service(StaticRepository([row.model_copy(update={field: value})])).predict(
                    data_pack=row.data_pack,
                    hazard_id=row.hazard_id,
                    graph_version=row.graph_version,
                    impact_version=row.impact_version,
                )

    def test_model_failure_is_reported_as_service_unavailable(self) -> None:
        row = JsonFeatureRepository(FEATURES).features_for(
            data_pack="dev-mini",
            hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            graph_version="dev-mini-v1",
            impact_version="intersects-v1",
        )[0]
        service = RiskModelService(BrokenBundle(), StaticRepository([row]))  # type: ignore[arg-type]

        with self.assertRaisesRegex(RuntimeError, "risk inference failed"):
            service.predict(
                data_pack=row.data_pack,
                hazard_id=row.hazard_id,
                graph_version=row.graph_version,
                impact_version=row.impact_version,
            )


if __name__ == "__main__":
    unittest.main()
