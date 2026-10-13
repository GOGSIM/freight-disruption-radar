from __future__ import annotations

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

from ml.features.builder import build_dataset
from ml.features.io import read_jsonl
from ml.training.pipeline import (
    MODEL_NAMES,
    CandidateResult,
    FeaturePreprocessor,
    _candidate_selection_key,
    load_artifact,
    save_artifact,
    sha256_file,
    train_and_compare,
)

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "sample" / "dev-mini" / "ml" / "historical-source-v1.jsonl"


class TrainingPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            import joblib  # noqa: F401
            import sklearn  # noqa: F401
            import xgboost  # noqa: F401
        except ModuleNotFoundError as exc:
            raise unittest.SkipTest(f"ML extras are not installed: {exc}") from exc
        cls.observations = build_dataset(read_jsonl(SOURCE))
        cls.dataset_sha256 = sha256_file(SOURCE)

    def test_preprocessor_imputes_missing_values_and_ignores_unknown_categories(self) -> None:
        preprocessor = FeaturePreprocessor.fit(self.observations[:9])
        row = self.observations[0].model_copy(
            update={"baseline_value_usd": None, "hazard_type": "unknown-hazard"}
        )

        matrix = preprocessor.transform([row])

        self.assertEqual(matrix.shape, (1, len(preprocessor.output_names)))
        self.assertTrue(all(math.isfinite(float(value)) for value in matrix[0]))

    def test_all_week_6_7_models_train_deterministically(self) -> None:
        first = train_and_compare(
            self.observations,
            candidates=MODEL_NAMES,
            dataset_sha256=self.dataset_sha256,
        )
        second = train_and_compare(
            self.observations,
            candidates=MODEL_NAMES,
            dataset_sha256=self.dataset_sha256,
        )

        self.assertEqual(first.winner.model_name, second.winner.model_name)
        self.assertEqual(first.winner.model_version, second.winner.model_version)
        self.assertEqual(first.report(), second.report())
        probabilities = first.winner.predict_probabilities(self.observations)
        self.assertTrue(all(0.0 <= value <= 1.0 for value in probabilities))

    def test_zero_brier_score_wins_validation_tie_break(self) -> None:
        candidates = (
            CandidateResult(
                "logistic_regression",
                {"average_precision": 1.0, "brier_score": 0.2},
            ),
            CandidateResult(
                "random_forest",
                {"average_precision": 1.0, "brier_score": 0.0},
            ),
        )

        winner = min(candidates, key=_candidate_selection_key)

        self.assertEqual(winner.model_name, "random_forest")

    def test_artifact_round_trip_preserves_feature_order_and_checksum(self) -> None:
        result = train_and_compare(
            self.observations,
            candidates=("logistic_regression",),
            dataset_sha256=self.dataset_sha256,
        )
        with tempfile.TemporaryDirectory() as directory:
            metadata = save_artifact(
                result.winner,
                directory,
                dataset_sha256=self.dataset_sha256,
                report=result.report(),
            )
            loaded, loaded_metadata = load_artifact(directory)

            self.assertEqual(
                loaded.preprocessor.output_names,
                result.winner.preprocessor.output_names,
            )
            self.assertEqual(loaded_metadata["artifact_sha256"], metadata["artifact_sha256"])
            self.assertEqual(loaded_metadata["config_version"], "week-6-7-v1")
            self.assertEqual(
                loaded_metadata["training_cutoff_at"],
                "2025-12-01T00:00:00+00:00",
            )

            metadata_path = Path(directory) / "metadata.json"
            tampered = json.loads(metadata_path.read_text(encoding="utf-8"))
            tampered["feature_schema_version"] = "risk-features-v0"
            metadata_path.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "feature schema"):
                load_artifact(directory)

            tampered["feature_schema_version"] = result.winner.feature_schema_version
            tampered["artifact_sha256"] = "0" * 64
            metadata_path.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                load_artifact(directory)

    def test_feature_schema_mismatch_is_rejected_after_loading(self) -> None:
        result = train_and_compare(
            self.observations,
            candidates=("logistic_regression",),
            dataset_sha256=self.dataset_sha256,
        )
        row = copy.deepcopy(self.observations[0])
        object.__setattr__(row, "feature_schema_version", "risk-features-v0")

        with self.assertRaisesRegex(ValueError, "feature schema mismatch"):
            result.winner.predict_probabilities([row])


if __name__ == "__main__":
    unittest.main()
