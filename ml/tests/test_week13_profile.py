"""Regression checks for the W13 benchmark setup and fixed SQL baseline."""

import json
import sys
from argparse import Namespace
from types import ModuleType
from unittest.mock import patch

import pytest

from ml.cli import _write_heldout_features
from ml.tests.test_week12 import rows
from ml.training.pipeline import save_artifact, sha256_file
from ml.training.week12 import HOUSTON_GRAPH, train_week12
from scripts import profile_week13


def test_houston_batch_profile_validates_trusted_service_then_excludes_registry(
    tmp_path, monkeypatch
):
    trained = train_week12(rows(), dataset_sha256="a" * 64,
                           candidates=("logistic_regression",))
    features = tmp_path / "heldout.json"
    _write_heldout_features(str(features), trained.split.test)
    report = trained.report()
    report["export"] = {"data_pack": "osm-houston-downtown"}
    report["heldout_features_sha256"] = sha256_file(features)
    artifact = tmp_path / "artifact"
    save_artifact(trained.winner, artifact, dataset_sha256="a" * 64, report=report)
    contexts = tmp_path / "contexts.json"
    hazards = sorted({row.hazard_id for row in trained.split.test})
    contexts.write_text(json.dumps([
        {"data_pack": "osm-houston-downtown", "hazard_id": hazard,
         "graph_version": HOUSTON_GRAPH, "impact_version": "intersects-v1",
         "model_version": trained.winner.model_version}
        for hazard in hazards
    ]), encoding="utf-8")
    monkeypatch.setenv("RISK_ARTIFACT_DIR", str(artifact))
    monkeypatch.setenv("RISK_FEATURE_SOURCE", "json")
    monkeypatch.setenv("RISK_FEATURES_PATH", str(features))
    monkeypatch.setenv("RISK_PREDICTION_STORE", "postgres")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused/benchmark")
    monkeypatch.setenv("RISK_MODEL_VERSION", trained.winner.model_version)
    args = Namespace(contexts=contexts, iterations=2, warmup=0)
    with patch("ml.inference.store.PredictionStore.record", side_effect=AssertionError(
        "benchmark must not persist"
    )):
        result = profile_week13.profile_batch(args)
    assert result["context_count"] == len(hazards)
    assert result["store_configured_at_initialization"] is True
    assert len(result["samples_ms"]["batched_ms"]) == 2

    monkeypatch.setenv("RISK_PREDICTION_STORE", "off")
    with pytest.raises(ValueError, match="Houston artifact and held-out feature export"):
        profile_week13.profile_batch(args)


def test_sql_baseline_is_immutable_and_independent_of_main(tmp_path, monkeypatch):
    query = profile_week13.load_before_sql()
    assert query.count("%s") == 4
    assert "/* risk-feature-baseline */" in query
    baseline = tmp_path / "before.sql"
    baseline.write_text(query, encoding="utf-8")
    monkeypatch.setattr(profile_week13, "BEFORE_SQL", baseline)
    with patch.object(profile_week13.subprocess, "run", side_effect=AssertionError(
        "baseline must not read a Git ref"
    )):
        assert profile_week13.load_before_sql() == query
    baseline.write_text(query + "-- changed\n", encoding="utf-8")
    with pytest.raises(ValueError, match="baseline SQL has changed"):
        profile_week13.load_before_sql()


def test_sql_profile_runs_without_a_main_ref(monkeypatch):
    baseline = {
        "edge_id": 103, "baseline_tonnage": 5.0, "commodity_count": 1,
        "freight_release_id": 2, "period_end": "2026-01-01",
        "baseline_value_usd": 10.0,
    }

    class Cursor:
        def __init__(self, values):
            self.values = values

        def fetchall(self):
            return self.values

        def fetchone(self):
            return self.values[0]

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def execute(self, query, params=()):
            if query.startswith("SET TRANSACTION"):
                return Cursor([])
            if query.startswith("EXPLAIN"):
                assert len(params) == (5 if "with impacted as" in query else 4)
                return Cursor([{"QUERY PLAN": [{"Execution Time": 1.0}]}])
            if "/* risk-feature-hazard */" in query:
                return Cursor([{"id": 7}])
            if "/* risk-feature-runs */" in query:
                return Cursor([{
                    "id": 9, "graph_version": "dev-mini-v1",
                    "impact_version": "intersects-v1", "computed_at": 1,
                    "network_release_id": 1,
                }])
            if "/* risk-feature-rows */" in query:
                return Cursor([{"edge_id": 103}])
            if "/* risk-feature-baseline */" in query:
                assert len(params) == (5 if "with impacted as" in query else 4)
                return Cursor([baseline])
            raise AssertionError("unexpected query")

    fake_psycopg = ModuleType("psycopg")
    fake_psycopg.connect = lambda *_args, **_kw: Connection()
    fake_rows = ModuleType("psycopg.rows")
    fake_rows.dict_row = object()
    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", fake_rows)
    args = Namespace(
        database_url="postgresql://unused", hazard_id="dev-mini:noaa:test",
        graph_version="dev-mini-v1", impact_version="intersects-v1",
        warmup=0, iterations=1,
    )
    with patch.object(profile_week13.subprocess, "run", side_effect=AssertionError(
        "SQL profile must not read main"
    )):
        result = profile_week13.profile_sql(args)
    assert result["result_equivalent"]
    assert result["old_query_sha256"] == profile_week13.BEFORE_SQL_SHA256
    assert result["summary"]["old_ms"]["median_ms"] == 1.0
