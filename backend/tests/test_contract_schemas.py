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
            "route-comparison.json": RouteComparisonResponse,
        }

        for filename, contract in cases.items():
            with self.subTest(filename=filename):
                payload = self.load(filename)
                if isinstance(contract, TypeAdapter):
                    contract.validate_python(payload)
                else:
                    contract.model_validate(payload)

    def test_route_edge_ids_preserve_the_full_int64_range(self) -> None:
        payload = self.load("route-comparison.json")
        payload["shortest"]["edge_ids"] = ["9223372036854775807"]

        response = RouteComparisonResponse.model_validate(payload)

        self.assertEqual(response.shortest.edge_ids, ["9223372036854775807"])

    def test_route_edge_ids_reject_json_numbers(self) -> None:
        payload = self.load("route-comparison.json")
        payload["shortest"]["edge_ids"] = [9223372036854775807]

        with self.assertRaises(ValueError):
            RouteComparisonResponse.model_validate(payload)

    def test_route_variant_rejects_nonfinite_negative_or_inconsistent_metrics(self) -> None:
        geometry = {"type": "LineString", "coordinates": [[0, 0], [1, 1]]}
        base = {
            "edge_ids": ["1"],
            "distance_m": 1.0,
            "weighted_risk": 0.2,
            "max_edge_risk": 0.3,
            "geometry": geometry,
        }

        for invalid_distance in (-1.0, float("inf"), float("nan")):
            with self.subTest(distance_m=invalid_distance), self.assertRaises(ValidationError):
                RouteVariant.model_validate({**base, "distance_m": invalid_distance})

        with self.assertRaisesRegex(ValidationError, "at least one edge"):
            RouteVariant.model_validate({**base, "edge_ids": []})
        with self.assertRaisesRegex(ValidationError, "maximum edge risk"):
            RouteVariant.model_validate({**base, "weighted_risk": 0.4})

    def test_route_variant_rejects_invalid_geometry_and_zero_route_data(self) -> None:
        positive = {
            "edge_ids": ["1"],
            "distance_m": 1.0,
            "weighted_risk": 0.2,
            "max_edge_risk": 0.3,
        }
        invalid_geometries = (
            None,
            {"garbage": 1},
            {"type": "LineString", "coordinates": [[181, 0], [1, 1]]},
            {"type": "LineString", "coordinates": [[0, 0]]},
        )

        for geometry in invalid_geometries:
            with self.subTest(geometry=geometry), self.assertRaises(ValidationError):
                RouteVariant.model_validate({**positive, "geometry": geometry})

        with self.assertRaisesRegex(ValidationError, "zero-length"):
            RouteVariant(
                edge_ids=["1"],
                distance_m=0.0,
                weighted_risk=0.0,
                max_edge_risk=0.0,
                geometry=None,
            )

    def test_route_response_requires_available_shortest_and_nonblank_versions(self) -> None:
        payload = self.load("route-comparison.json")
        payload["graph_version"] = "   "
        with self.assertRaises(ValidationError):
            RouteComparisonResponse.model_validate(payload)

        payload = self.load("route-comparison.json")
        payload["shortest"] = {
            "status": "unavailable",
            "edge_ids": [],
            "distance_m": None,
            "weighted_risk": None,
            "max_edge_risk": None,
            "geometry": None,
            "reason": "not found",
        }
        with self.assertRaisesRegex(ValidationError, "shortest route"):
            RouteComparisonResponse.model_validate(payload)


if __name__ == "__main__":
    unittest.main()
