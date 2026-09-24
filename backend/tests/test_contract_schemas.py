from __future__ import annotations

import json
import unittest
from pathlib import Path

from pydantic import TypeAdapter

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


if __name__ == "__main__":
    unittest.main()

