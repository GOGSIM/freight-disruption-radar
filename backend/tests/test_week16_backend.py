"""Reproduction must reject missing, drifting or invalid model probabilities."""

import copy

import pytest

from ml.features.builder import build_dataset
from ml.features.io import read_jsonl, write_observations
from scripts.verify_week16_backend import MODEL_IDENTITIES, SOURCE, compare_runs, pinned_identity


def sample():
    return {"dataset_sha256": "same", "model_version": "same", "feature_schema_version": "v1",
            "audit": {"ok": True}, "training": {"split": [9, 3, 3]},
            "probabilities": [0.25] * 15}


@pytest.mark.parametrize("change", ["dataset", "prediction", "missing", "nan", "out-of-range"])
def test_reproduction_rejects_drift(change):
    first = sample()
    second = copy.deepcopy(first)
    if change == "dataset":
        second["dataset_sha256"] = "foreign"
    elif change == "prediction":
        second["probabilities"][0] += 0.01
    elif change == "missing":
        second["probabilities"].pop()
    elif change == "nan":
        second["probabilities"][0] = float("nan")
    else:
        first["probabilities"][0] = second["probabilities"][0] = 1.5
    with pytest.raises(ValueError):
        compare_runs(first, second)


def test_reproduction_compares_predictions_without_requiring_pickle_identity():
    first, second = sample(), sample()
    first["artifact_sha256"], second["artifact_sha256"] = "platform-one", "platform-two"
    compare_runs(first, second)


def test_only_pinned_lf_and_crlf_datasets_are_accepted(tmp_path):
    path = tmp_path / "features.jsonl"
    write_observations(path, build_dataset(read_jsonl(SOURCE)))
    lf = path.read_bytes().replace(b"\r\n", b"\n")
    for content in (lf, lf.replace(b"\n", b"\r\n")):
        digest, model = pinned_identity(content)
        assert MODEL_IDENTITIES[digest] == model
    with pytest.raises(ValueError, match="dataset changed"):
        pinned_identity(lf.replace(b'"edge_id": "101"', b'"edge_id": "999"'))
