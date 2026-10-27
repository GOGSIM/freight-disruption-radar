from __future__ import annotations

import importlib.util
import os
from dataclasses import replace

import pytest

from backend.app.routing import RouterRegistry, compare_shortest_route
from backend.app.schemas import RouteCompareRequest
from backend.app.settings import psycopg_database_url
from etl.manifest import load_manifest
from etl.providers.road_graph import (
    RoadEdgeRecord,
    RoadGraphPostgresStore,
    RoadGraphProvider,
    RoadGraphSnapshot,
    RoadNodeRecord,
)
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
    features = service.repository.features_for(
        data_pack="dev-mini",
        hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
        graph_version="dev-mini-v1",
        impact_version="intersects-v1",
    )
    by_edge = {row.edge_id: row for row in features}
    assert by_edge["103"].baseline_tonnage == 150000
    assert by_edge["101"].baseline_tonnage == 90000
    assert by_edge["103"].baseline_value_usd == 240000000
    assert by_edge["101"].baseline_value_usd == 144000000
    assert len(by_edge["103"].source_release_ids) == 2

    neutral = compare_shortest_route(request(0), registry=registry, risk_service=service)
    assert neutral.safest == neutral.shortest

    risk_aware = compare_shortest_route(request(2), registry=registry, risk_service=service)
    assert risk_aware.shortest.edge_ids == ["101", "103", "105"]
    assert risk_aware.safest.edge_ids == ["107", "109", "111"]
    assert risk_aware.safest.weighted_risk < risk_aware.shortest.weighted_risk


def test_published_graph_is_noop_when_bootstrap_reloads_identical_snapshot():
    database_url = psycopg_database_url()
    assert database_url is not None
    provider = RoadGraphProvider(
        manifest_path="data/sample/dev-mini/manifest.yaml", database_url=database_url
    )
    result = provider.run()
    assert result.validation.ok
    assert result.load is not None
    assert result.load.skipped_count == 18


@pytest.mark.skipif(
    os.getenv("WEEK8_DISPOSABLE_TEST_DB") != "1",
    reason="Precision regression writes a dedicated graph into a disposable CI volume",
)
def test_precise_geometry_reimport_is_noop_and_changed_geometry_is_rejected():
    database_url = psycopg_database_url()
    assert database_url is not None
    coordinates = [(-95.123456789123, 29.123456789123),
                   (-95.123456781234, 29.123456781234)]
    snapshot = RoadGraphSnapshot(
        data_pack_id="precision-regression",
        graph_version="precision-regression-v1",
        network_release_id=2026102501,
        nodes=(
            RoadNodeRecord(node_id=9200001, lon=coordinates[0][0], lat=coordinates[0][1]),
            RoadNodeRecord(node_id=9200002, lon=coordinates[1][0], lat=coordinates[1][1]),
        ),
        edges=(RoadEdgeRecord(
            edge_id=9200003, from_node=9200001, to_node=9200002,
            distance_m=25.0, road_class="synthetic", geometry=coordinates,
        ),),
    )
    manifest = load_manifest("data/sample/dev-mini/manifest.yaml").model_copy(
        update={"name": "precision-regression"}
    )
    store = RoadGraphPostgresStore(database_url)
    first = store.replace_snapshot(snapshot, manifest)
    assert first.inserted_count + first.skipped_count == 3
    assert store.replace_snapshot(snapshot, manifest).skipped_count == 3

    changed_edge = snapshot.edges[0].model_copy(update={
        "geometry": [coordinates[0], (-95.123456781235, 29.123456781234)],
    })
    with pytest.raises(ValueError, match="new graph version"):
        store.replace_snapshot(replace(snapshot, edges=(changed_edge,)), manifest)
