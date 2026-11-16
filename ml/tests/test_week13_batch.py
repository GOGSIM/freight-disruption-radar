"""W13 offline batch inference preserves W12 per-hazard identity and errors."""

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from ml.inference.explanations import RawExplanation
from ml.inference.identity import batch_fingerprint
from ml.inference.service import (
    JsonFeatureRepository,
    RiskContextMismatch,
    RiskInferenceContext,
    RiskModelService,
)

FEATURES = "data/sample/dev-mini/ml/risk-features-v1.json"
FLOOD = RiskInferenceContext(
    data_pack="dev-mini",
    hazard_id="dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD",
    graph_version="dev-mini-v1",
    impact_version="intersects-v1",
)
EMPTY = RiskInferenceContext(
    data_pack="dev-mini",
    hazard_id="dev-mini:gdacs:TC-2026-0001",
    graph_version="dev-mini-v1",
    impact_version="intersects-v1",
)


class Bundle:
    model_version = "batch-test"
    feature_schema_version = "risk-features-v1"

    def __init__(self):
        self.calls = 0

    def predict_probabilities(self, rows):
        self.calls += 1
        return [0.25 + (int(row.edge_id) % 4) / 10 for row in rows]


def service(store=None):
    bundle = Bundle()
    result = RiskModelService(
        bundle, JsonFeatureRepository(FEATURES),
        clock=lambda: datetime(2026, 11, 13, tzinfo=UTC),
        prediction_store=store,
        artifact_metadata={"artifact_sha256": "a" * 64} if store else None,
        artifact_uri="/trusted/model" if store else None,
    )
    return result, bundle


def test_batch_matches_single_and_infers_once():
    batched, bundle = service()
    result = batched.predict_many([FLOOD, EMPTY])
    assert bundle.calls == 1
    assert [item.model_dump() for item in result] == [
        service()[0].predict(**context.model_dump()).model_dump()
        for context in (FLOOD, EMPTY)
    ]
    assert result[1].edge_risks == []
    assert batch_fingerprint(result[0]) != batch_fingerprint(result[1])


def test_batch_validates_every_context_before_inference_or_persistence():
    store = Mock()
    batched, bundle = service(store)
    bad = FLOOD.model_copy(update={"graph_version": "wrong"})
    with pytest.raises(RiskContextMismatch):
        batched.predict_many([FLOOD, bad])
    assert bundle.calls == 0
    store.record.assert_not_called()
    with pytest.raises(RiskContextMismatch, match="duplicate inference context"):
        batched.predict_many([FLOOD, FLOOD])


def test_batch_explains_once_and_records_separate_fingerprints():
    store = Mock()
    batched, _bundle = service(store)

    def explanations(_bundle, rows):
        return [
            RawExplanation(row.edge_id, "tree-shap", "raw-margin", 0.0, [])
            for row in rows
        ]

    with patch("ml.inference.explanations.explain_rows", side_effect=explanations) as explain:
        batches = batched.predict_many([FLOOD, EMPTY])
    explain.assert_called_once()
    assert store.record.call_count == 2
    for call, batch in zip(store.record.call_args_list, batches, strict=True):
        assert call.args[0] == batch
        assert call.args[5] == batch_fingerprint(batch)
        assert {row.edge_id for row in call.args[1]} == {
            item.edge_id for item in call.args[2]
        }


def test_two_nonempty_hazards_keep_their_lineage_when_order_changes(tmp_path):
    export = json.loads(Path(FEATURES).read_text(encoding="utf-8"))
    cloned = json.loads(json.dumps(export["hazards"][0]))
    cloned["hazard_id"] = "dev-mini:noaa:W14-SECOND-FLOOD"
    for calculation in cloned["calculations"]:
        for row in calculation["features"]:
            row["hazard_id"] = cloned["hazard_id"]
    export["hazards"].append(cloned)
    source = tmp_path / "features.json"
    source.write_text(json.dumps(export), encoding="utf-8")
    second = FLOOD.model_copy(update={"hazard_id": cloned["hazard_id"]})
    store = Mock()
    bundle = Bundle()
    batched = RiskModelService(
        bundle, JsonFeatureRepository(source),
        clock=lambda: datetime(2026, 11, 13, tzinfo=UTC),
        prediction_store=store,
        artifact_metadata={"artifact_sha256": "a" * 64},
        artifact_uri="/trusted/model",
    )

    def explanations(_bundle, rows):
        return [RawExplanation(row.edge_id, "tree-shap", "raw-margin", 0.0, [])
                for row in rows]

    with patch("ml.inference.explanations.explain_rows", side_effect=explanations):
        first = batched.predict_many([FLOOD, second])
        reversed_batches = batched.predict_many([second, FLOOD])
    assert bundle.calls == 2
    assert [item.hazard_id for item in first] == [FLOOD.hazard_id, second.hazard_id]
    assert {item.hazard_id: batch_fingerprint(item) for item in first} == {
        item.hazard_id: batch_fingerprint(item) for item in reversed_batches
    }
    assert len({batch_fingerprint(item) for item in first}) == 2
    for call in store.record.call_args_list:
        batch, rows, explanations = call.args[:3]
        assert rows and {row.hazard_id for row in rows} == {batch.hazard_id}
        assert {item.edge_id for item in explanations} == {
            item.edge_id for item in batch.edge_risks
        }
