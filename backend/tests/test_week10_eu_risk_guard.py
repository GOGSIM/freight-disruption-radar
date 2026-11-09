from __future__ import annotations

import pytest

from backend.app.routing import compare_shortest_route
from backend.app.schemas import RouteCompareRequest
from ml.inference.service import RiskServiceUnavailable


def test_eu_risk_rejected_before_router_or_model() -> None:
    request = RouteCompareRequest.model_validate(
        {
            "data_pack": "eu-nl-de-be-2024",
            "origin_node_id": "1",
            "destination_node_id": "2",
            "risk_context": {
                "hazard_id": "eu-nl-de-be-2024:gdacs:FL:1102757:2",
                "impact_version": "intersects-v1",
                "risk_lambda": 2,
            },
        }
    )
    with pytest.raises(RiskServiceUnavailable, match="no validated EU"):
        compare_shortest_route(request, registry=object(), risk_service=object())
