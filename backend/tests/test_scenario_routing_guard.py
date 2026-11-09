"""A declared scenario must never silently become an ordinary baseline route."""

import pytest

from backend.app.routing import RouterBindingUnavailable, compare_shortest_route
from backend.app.schemas import RouteCompareRequest


def test_direct_routing_without_scenario_orchestration_rejects_scenario_id():
    request = RouteCompareRequest.model_validate(
        {
            "data_pack": "dev-mini",
            "origin_node_id": "1",
            "destination_node_id": "6",
            "scenario_id": "11111111-1111-4111-8111-111111111111",
        }
    )
    with pytest.raises(RouterBindingUnavailable, match="Scenario API"):
        compare_shortest_route(request, registry=object())
