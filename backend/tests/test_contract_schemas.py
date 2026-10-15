from __future__ import annotations

import json
import unittest
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from backend.app.schemas import (
    ApiErrorEnvelope,
    DataPackResponse,
    FreightSummaryResponse,
    HazardDetailResponse,
    HazardExposureResponse,
    HazardListItem,
    RegionResponse,
    RiskPredictionResponse,
    RiskPredictRequest,
    RiskPredictResponse,
    RoadFeatureProperties,
    RouteCompareRequest,
    RouteComparisonResponse,
    RouteVariant,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "contracts" / "examples"


class ContractSchemaTests(unittest.TestCase):
    def load(self, name: str):
        return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))

    def test_all_bootstrap_examples_validate_against_pydantic_contracts(self) -> None:
        cases = {
            "api-error.json": ApiErrorEnvelope,
            "data-packs.json": TypeAdapter(list[DataPackResponse]),
            "freight-summary.json": FreightSummaryResponse,
            "hazard-detail.json": HazardDetailResponse,
            "hazard-exposure.json": HazardExposureResponse,
            "hazards.json": TypeAdapter(list[HazardListItem]),
            "regions.json": TypeAdapter(list[RegionResponse]),
            "risk-prediction.json": RiskPredictionResponse,
            "risk-predict-request.json": RiskPredictRequest,
            "risk-predict-response.json": RiskPredictResponse,
            "route-comparison.json": RouteComparisonResponse,
            "route-request.json": RouteCompareRequest,
        }

        for filename, contract in cases.items():
            with self.subTest(filename=filename):
                payload = self.load(filename)
                if isinstance(contract, TypeAdapter):
                    contract.validate_python(payload)
                else:
                    contract.model_validate(payload)

    def test_default_frontend_request_keeps_risk_context_after_rest_validation(self) -> None:
        payload = self.load("route-request.json")
        request = RouteCompareRequest.model_validate(payload)
        self.assertIsNotNone(request.risk_context)
        self.assertEqual(request.risk_context.risk_lambda, 2)
        self.assertEqual(request.risk_context.hazard_id, payload["risk_context"]["hazard_id"])
        self.assertEqual(request.risk_context.impact_version, payload["risk_context"]["impact_version"])
        self.assertNotIn("risk_lambda", payload)

    def test_hazard_severity_accepts_explicit_unknown_and_valid_numbers(self) -> None:
        for model, payload in (
            (HazardListItem, self.load("hazards.json")[0]),
            (HazardDetailResponse, self.load("hazard-detail.json")),
        ):
            for severity in (None, 0, 0.5, 1):
                with self.subTest(model=model.__name__, severity=severity):
                    result = model.model_validate({**payload, "severity": severity})
                    self.assertEqual(result.model_dump(mode="json")["severity"], severity)

    def test_hazard_severity_rejects_invalid_numbers_and_missing_field(self) -> None:
        for model, payload in (
            (HazardListItem, self.load("hazards.json")[0]),
            (HazardDetailResponse, self.load("hazard-detail.json")),
        ):
            for severity in (-0.1, 1.1, float("nan"), float("inf")):
                with self.subTest(model=model.__name__, severity=severity):
                    with self.assertRaises(ValidationError):
                        model.model_validate({**payload, "severity": severity})
            with self.assertRaises(ValidationError):
                model.model_validate({k: v for k, v in payload.items() if k != "severity"})

    def test_route_contract_accepts_canonical_signed_int64_ids(self) -> None:
        for edge_id in (
            "-9223372036854775808",
            "-1",
            "0",
            "9223372036854775807",
        ):
            with self.subTest(edge_id=edge_id):
                variant = RouteVariant(
                    edge_ids=[edge_id],
                    distance_m=1.0,
                    weighted_risk=0.1,
                    max_edge_risk=0.1,
                    geometry={"type": "LineString", "coordinates": [[0, 0], [1, 1]]},
                )
                self.assertEqual(variant.edge_ids, [edge_id])
                self.assertEqual(
                    RoadFeatureProperties(
                        edge_id=edge_id, road_class="unclassified"
                    ).edge_id,
                    edge_id,
                )

    def test_route_contract_rejects_noncanonical_or_out_of_range_ids(self) -> None:
        for edge_id in (
            "-0",
            "+1",
            "01",
            "-9223372036854775809",
            "9223372036854775808",
        ):
            with self.subTest(edge_id=edge_id), self.assertRaises(ValidationError):
                RouteVariant(
                    edge_ids=[edge_id],
                    distance_m=1.0,
                    weighted_risk=0.1,
                    max_edge_risk=0.1,
                    geometry={"type": "LineString", "coordinates": [[0, 0], [1, 1]]},
                )

    def test_route_request_accepts_signed_int64_node_ids(self) -> None:
        request = RouteCompareRequest(
            origin_node_id="-9223372036854775808",
            destination_node_id="9223372036854775807",
        )

        self.assertEqual(request.origin_node_id, "-9223372036854775808")
        self.assertEqual(request.destination_node_id, "9223372036854775807")

    def test_zero_route_requires_empty_edges_zero_risk_and_null_geometry(self) -> None:
        valid = RouteVariant(
            edge_ids=[],
            distance_m=0,
            weighted_risk=0,
            max_edge_risk=0,
            geometry=None,
        )
        self.assertEqual(valid.edge_ids, [])

        invalid_variants = (
            {
                "edge_ids": ["1"],
                "distance_m": 0,
                "weighted_risk": 0,
                "max_edge_risk": 0,
                "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]},
            },
            {
                "edge_ids": [],
                "distance_m": 0,
                "weighted_risk": 0.1,
                "max_edge_risk": 0.1,
                "geometry": None,
            },
            {
                "edge_ids": [],
                "distance_m": 0,
                "weighted_risk": 0,
                "max_edge_risk": 0,
                "geometry": {"type": "LineString", "coordinates": [[0, 0], [0, 0]]},
            },
        )
        for variant in invalid_variants:
            with self.subTest(variant=variant), self.assertRaises(ValidationError):
                RouteVariant.model_validate(variant)

    def test_positive_route_requires_edges_and_geometry(self) -> None:
        common = {
            "distance_m": 1,
            "weighted_risk": 0.1,
            "max_edge_risk": 0.1,
        }
        with self.assertRaises(ValidationError):
            RouteVariant.model_validate(
                {
                    **common,
                    "edge_ids": [],
                    "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 1]]},
                }
            )
        with self.assertRaises(ValidationError):
            RouteVariant.model_validate({**common, "edge_ids": ["1"], "geometry": None})


if __name__ == "__main__":
    unittest.main()
