from __future__ import annotations

import sys
from datetime import UTC, date, datetime
from types import ModuleType

import pytest

from ml.inference.postgres import BASELINE_QUERY, PostgresFeatureRepository
from ml.inference.service import RiskContextMismatch, RiskEntityNotFound, RiskFeaturesUnavailable

HAZARD_ID = "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD"
NOW = datetime(2026, 9, 15, 12, tzinfo=UTC)


def repository(*, hazards=None, runs=None, features=None, baseline=None, metadata=None):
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
                "edge_id": 103,
                "baseline_tonnage": 150000.0,
                "baseline_value_usd": 240000000.0,
                "commodity_count": 2,
                "freight_release_id": 2,
                "period_end": date(2026, 1, 1),
            }
        ],
        "risk-feature-baseline-metadata": metadata
        if metadata is not None
        else [{"freight_release_id": 2, "period_end": date(2026, 1, 1)}],
    }

    def query(sql, _params):
        return next(value for key, value in responses.items() if f"/* {key} */" in sql)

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
    assert row.baseline_tonnage == 150000.0
    assert row.source_release_ids == [1, 2]
    assert row.freight_feature_at == datetime(2026, 1, 1, tzinfo=UTC)


def test_edge_without_assigned_freight_has_zero_baseline():
    row = fetch(repository(features=[{
        "edge_id": 104, "road_class": "synthetic", "edge_length_m": 1000.0,
    }]))[0]
    assert row.baseline_tonnage == 0.0
    assert row.baseline_value_usd == 0.0
    assert row.commodity_count == 0


def test_no_impacted_freight_still_uses_valid_release_metadata():
    row = fetch(repository(baseline=[]))[0]
    assert row.baseline_tonnage == 0.0
    assert row.source_release_ids == [1, 2]


def test_missing_freight_release_is_unavailable():
    with pytest.raises(RiskFeaturesUnavailable, match="freight baseline"):
        fetch(repository(metadata=[]))


def test_duplicate_freight_edge_is_rejected():
    baseline = {
        "edge_id": 103, "baseline_tonnage": 10.0, "baseline_value_usd": 20.0,
        "commodity_count": 1, "freight_release_id": 2,
        "period_end": date(2026, 1, 1),
    }
    with pytest.raises(RiskContextMismatch, match="duplicate edge freight"):
        fetch(repository(baseline=[baseline, baseline]))


def test_freight_features_are_edge_specific_not_pack_totals():
    baselines = [
        {"edge_id": edge, "baseline_tonnage": tonnage,
         "baseline_value_usd": value, "commodity_count": count,
         "freight_release_id": 2, "period_end": date(2026, 1, 1)}
        for edge, tonnage, value, count in (
            (101, 90000.0, 144000000.0, 1),
            (103, 150000.0, 240000000.0, 2),
        )
    ]
    rows = fetch(repository(
        baseline=baselines,
        features=[
            {"edge_id": edge, "road_class": "synthetic", "edge_length_m": 1000.0}
            for edge in (101, 103)
        ],
    ))
    assert [row.baseline_tonnage for row in rows] == [90000.0, 150000.0]
    assert [row.commodity_count for row in rows] == [1, 2]


def test_baseline_query_is_scoped_to_impact_run_and_aggregates_route_values_once():
    seen = []
    fixture_query = repository()._query_runner

    def capture(query, params):
        seen.append((query, params))
        return fixture_query(query, params)

    fetch(PostgresFeatureRepository("postgresql://unused", query_runner=capture))
    query, params = seen[-1]
    assert query == BASELINE_QUERY
    assert params == (9, 1, "dev-mini-v1", 1, "dev-mini-v1")
    assert "where run_id=%s" in query
    assert "select distinct re.assignment_id, re.edge_id" in query
    assert "group by re.edge_id, f.source_release_id" in query


def test_all_feature_reads_share_one_repeatable_read_only_transaction(monkeypatch):
    events = []
    fixture_query = repository()._query_runner

    class FakeError(Exception):
        pass

    class FakeCursor:
        def __init__(self, rows):
            self.rows = rows

        def fetchall(self):
            return self.rows

    class FakeConnection:
        def __enter__(self):
            events.append("enter")
            return self

        def __exit__(self, *_args):
            events.append("exit")

        def execute(self, query, params=()):
            events.append(query.strip())
            if query.startswith("SET TRANSACTION"):
                return FakeCursor([])
            return FakeCursor(fixture_query(query, params))

    fake_psycopg = ModuleType("psycopg")
    fake_psycopg.Error = FakeError
    fake_psycopg.connect = lambda *_args, **_kwargs: FakeConnection()
    fake_rows = ModuleType("psycopg.rows")
    fake_rows.dict_row = object()
    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", fake_rows)

    rows = fetch(PostgresFeatureRepository("postgresql://unused"))
    assert len(rows) == 1
    assert events[0:2] == [
        "enter", "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY",
    ]
    assert [query.split("*/")[0] for query in events[2:-1]] == [
        "/* risk-feature-hazard ",
        "/* risk-feature-runs ",
        "/* risk-feature-rows ",
        "/* risk-feature-baseline-metadata ",
        "/* risk-feature-baseline ",
    ]
    assert events[-1] == "exit"
