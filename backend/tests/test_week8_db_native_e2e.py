from __future__ import annotations

import importlib.util
import os

import pytest

from backend.app.routing import RouterRegistry, compare_shortest_route
from backend.app.schemas import RouteCompareRequest
from backend.app.settings import psycopg_database_url
from ml.inference.postgres import PostgresFeatureRepository
from ml.inference.service import RiskModelService

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL")
    or not os.getenv("RISK_ARTIFACT_DIR")
    or importlib.util.find_spec("freight_router_py") is None,
    reason="Week 8 DB/native E2E requires PostgreSQL, artifact, and pybind module",
)


def request(risk_lambda: float) -> RouteCompareRequest:
    return RouteCompareRequest(
        data_pack="dev-mini",
        origin_node_id="1",
        destination_node_id="6",
        risk_context={
            "hazard_id": "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
            "impact_version": "intersects-v1",
            "risk_lambda": risk_lambda,
        },
    )


def test_postgis_features_model_and_native_router_form_one_vertical_slice():
    database_url = psycopg_database_url()
    assert database_url is not None
    service = RiskModelService.from_artifact(
        os.environ["RISK_ARTIFACT_DIR"],
        PostgresFeatureRepository(database_url),
    )
    registry = RouterRegistry.from_data_packs(strict=True)

    neutral = compare_shortest_route(request(0), registry=registry, risk_service=service)
    assert neutral.safest == neutral.shortest

    risk_aware = compare_shortest_route(request(2), registry=registry, risk_service=service)
    assert risk_aware.shortest.edge_ids == ["101", "103", "105"]
    assert risk_aware.safest.edge_ids == ["107", "109", "111"]
    assert risk_aware.safest.weighted_risk < risk_aware.shortest.weighted_risk
