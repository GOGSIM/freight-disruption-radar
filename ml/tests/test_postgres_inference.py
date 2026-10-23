from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ml.inference.postgres import PostgresFeatureRepository
from ml.inference.service import RiskContextMismatch, RiskEntityNotFound, RiskFeaturesUnavailable

HAZARD_ID = "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD"
NOW = datetime(2026, 9, 15, 12, tzinfo=UTC)


def repository(*, hazards=None, runs=None, features=None, baseline=None):
    responses = {
        "risk-feature-hazard": hazards
        if hazards is not None
        else [
            {
                "id": 7,
                "source_record_id": HAZARD_ID,
                "source_release_id": 1,
                "start_at": NOW,
                "severity": 0.81,
                "hazard_type": "flood",
                "geometry_confidence": 0.72,
            }
        ],
        "risk-feature-runs": runs
        if runs is not None
        else [
            {
                "id": 9,
                "network_release_id": 1,
                "graph_version": "dev-mini-v1",
                "impact_version": "intersects-v1",
                "method": "intersects",
                "buffer_m": 0.0,
                "computed_at": NOW,
                "status": "ready",
            }
        ],
        "risk-feature-rows": features
        if features is not None
        else [
            {
                "edge_id": 103,
                "road_class": "synthetic",
                "edge_length_m": 1000.0,
            }
        ],
        "risk-feature-baseline": baseline
        if baseline is not None
        else [
            {
                "baseline_tonnage": 150000.0,
                "baseline_value_usd": 240000000.0,
                "commodity_count": 2,
            }
        ],
    }

    def query(sql, _params):
        return next(value for key, value in responses.items() if key in sql)

    return PostgresFeatureRepository("postgresql://unused", query_runner=query)


def fetch(repo):
    return repo.features_for(
        data_pack="dev-mini",
        hazard_id=HAZARD_ID,
        graph_version="dev-mini-v1",
        impact_version="intersects-v1",
    )


def test_unknown_hazard_is_not_found():
    with pytest.raises(RiskEntityNotFound, match="unknown hazard"):
        fetch(repository(hazards=[]))


def test_absent_run_is_unavailable():
    with pytest.raises(RiskFeaturesUnavailable, match="has not started"):
        fetch(repository(runs=[]))


@pytest.mark.parametrize("state", ["pending", "failed"])
def test_incomplete_run_is_unavailable(state):
    run = {
        "id": 9,
        "network_release_id": 1,
        "graph_version": "dev-mini-v1",
        "impact_version": "intersects-v1",
        "method": "intersects",
        "buffer_m": 0.0,
        "computed_at": None,
        "status": state,
        "error": "calculation incomplete",
    }
    with pytest.raises(RiskFeaturesUnavailable, match=state):
        fetch(repository(runs=[run]))


def test_empty_ready_run_is_a_valid_empty_result():
    assert fetch(repository(features=[])) == []


def test_version_mismatch_is_a_conflict():
    runs = [
        {
            "id": 9,
            "network_release_id": 1,
            "graph_version": "other-graph",
            "impact_version": "intersects-v2",
            "method": "intersects",
            "buffer_m": 0.0,
            "computed_at": NOW,
            "status": "ready",
        }
    ]
    with pytest.raises(RiskContextMismatch, match="versions do not match"):
        fetch(repository(runs=runs))


def test_duplicate_edges_are_rejected():
    row = {"edge_id": 103, "road_class": "synthetic", "edge_length_m": 1000.0}
    with pytest.raises(RiskContextMismatch, match="duplicate prediction edge"):
        fetch(repository(features=[row, row]))


def test_unknown_road_edge_is_rejected():
    with pytest.raises(RiskContextMismatch, match="unknown road edge"):
        fetch(repository(features=[{"edge_id": 999, "road_class": None, "edge_length_m": None}]))


def test_only_dev_mini_is_supported_until_edge_freight_view_is_approved():
    with pytest.raises(RiskFeaturesUnavailable, match="only dev-mini"):
        repository().features_for(
            data_pack="other-pack",
            hazard_id="other-pack:noaa:test",
            graph_version="v1",
            impact_version="v1",
        )


def test_ready_rows_preserve_full_identity_and_signed_int64_contract():
    row = fetch(repository())[0]
    assert row.data_pack == "dev-mini"
    assert row.hazard_id == HAZARD_ID
    assert row.graph_version == "dev-mini-v1"
    assert row.impact_version == "intersects-v1"
    assert row.edge_id == "103"
    assert row.feature_schema_version == "risk-features-v1"
