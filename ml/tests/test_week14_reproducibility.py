"""W14 regression for the frozen W12 selection and W13 validation analysis."""

from __future__ import annotations

from ml.cli import _write_heldout_features
from ml.evaluation.week13 import validation_error_report
from ml.features.io import write_observations
from ml.tests.test_week12 import rows
from ml.training.pipeline import load_artifact, save_artifact, sha256_file
from ml.training.week12 import train_week12


def test_repeated_w12_training_is_reproducible_and_error_analysis_is_read_only(tmp_path):
    observations = rows()
    dataset = tmp_path / "history.jsonl"
    write_observations(dataset, observations)
    dataset_hash = sha256_file(dataset)
    runs = []

    for number in (1, 2):
        result = train_week12(observations, dataset_sha256=dataset_hash)
        destination = tmp_path / f"run-{number}"
        features = destination / "heldout.json"
        destination.mkdir()
        _write_heldout_features(str(features), result.split.test)
        metadata = save_artifact(
            result.winner, destination, dataset_sha256=dataset_hash,
            report=result.report(),
        )
        loaded, _ = load_artifact(destination)
        probabilities = loaded.predict_probabilities(result.split.test)
        artifact_before = sha256_file(destination / metadata["artifact_file"])
        errors = validation_error_report(loaded, result.split.validation)
        assert errors["partition"] == "validation"
        assert errors["threshold_matches_w12"] is True
        assert sha256_file(destination / metadata["artifact_file"]) == artifact_before
        assert not ({row.hazard_id for row in result.split.test}
                    & {item["hazard_id"] for item in errors["errors"]})
        runs.append({
            "report": result.report(),
            "metadata": {key: value for key, value in metadata.items() if key != "created_at"},
            "artifact_sha256": artifact_before,
            "heldout_sha256": sha256_file(features),
            "probabilities": probabilities,
            "errors": errors,
        })

    assert runs[0] == runs[1]
