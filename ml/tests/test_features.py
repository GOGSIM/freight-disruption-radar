from __future__ import annotations

import copy
import json
import unittest
from datetime import timedelta
from pathlib import Path

from pydantic import ValidationError

from ml.features.builder import build_dataset, build_observation
from ml.features.io import read_jsonl
from ml.features.leakage import FORBIDDEN_PREDICTORS, audit_leakage
from ml.features.schema import FeatureSourceRow, predictor_names
from ml.features.split import grouped_temporal_split

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data" / "sample" / "dev-mini" / "ml" / "historical-source-v1.jsonl"


class FeaturePipelineTests(unittest.TestCase):
    def rows(self) -> list[dict[str, object]]:
        return read_jsonl(SOURCE)

    def test_builder_applies_frozen_target_and_is_deterministic(self) -> None:
        first = build_observation(self.rows()[0])
        repeated = build_observation(self.rows()[0])

        self.assertFalse(first.high_impact_proxy)
        self.assertEqual(first.observation_id, repeated.observation_id)
        self.assertEqual(first.data_pack, "dev-mini")

    def test_predictor_allowlist_excludes_target_fields(self) -> None:
        selected = set(predictor_names("risk-features-v1"))

        self.assertFalse(selected.intersection(FORBIDDEN_PREDICTORS))
        self.assertNotIn("target_exposed_tonnage", selected)

    def test_post_cutoff_freight_feature_is_rejected(self) -> None:
        row = self.rows()[0]
        row["freight_feature_at"] = "2025-01-02T00:00:00Z"

        with self.assertRaisesRegex(ValidationError, "must not be newer"):
            FeatureSourceRow.model_validate(row)

    def test_non_finite_numeric_feature_is_rejected(self) -> None:
        row = self.rows()[0]
        row["hazard_severity"] = float("nan")

        with self.assertRaises(ValidationError):
            FeatureSourceRow.model_validate(row)

    def test_duplicate_observation_is_rejected(self) -> None:
        row = self.rows()[0]

        with self.assertRaisesRegex(ValueError, "duplicate feature observation"):
            build_dataset([row, copy.deepcopy(row)])

    def test_mixed_feature_schema_versions_are_rejected(self) -> None:
        first, second = self.rows()[:2]
        second["feature_schema_version"] = "risk-features-v0"

        with self.assertRaisesRegex(ValueError, "exactly one schema version"):
            build_dataset([first, second])

    def test_edge_id_must_fit_signed_int64(self) -> None:
        row = self.rows()[0]
        row["edge_id"] = str(2**63)

        with self.assertRaisesRegex(ValidationError, "signed 64-bit"):
            FeatureSourceRow.model_validate(row)

    def test_grouped_temporal_split_is_chronological_and_class_complete(self) -> None:
        observations = build_dataset(self.rows())
        split = grouped_temporal_split(observations)

        self.assertEqual([len(split.train), len(split.validation), len(split.test)], [9, 3, 3])
        self.assertLess(
            max(item.observation_time for item in split.train),
            min(item.observation_time for item in split.validation),
        )
        self.assertLess(
            max(item.observation_time for item in split.validation),
            min(item.observation_time for item in split.test),
        )
        hazard_groups = [
            {item.hazard_id for item in partition}
            for partition in (split.train, split.validation, split.test)
        ]
        self.assertFalse(hazard_groups[0].intersection(hazard_groups[1], hazard_groups[2]))
        for partition in (split.train, split.validation, split.test):
            self.assertEqual({item.high_impact_proxy for item in partition}, {False, True})

    def test_grouped_temporal_split_rejects_multiple_times_for_one_hazard(self) -> None:
        observations = build_dataset(self.rows())
        original = observations[0]
        later = original.model_copy(
            update={
                "observation_id": f"{original.observation_id}-later",
                "observation_time": original.observation_time + timedelta(days=400),
                "feature_cutoff_at": original.feature_cutoff_at + timedelta(days=400),
            }
        )

        with self.assertRaisesRegex(ValueError, "same observation_time"):
            grouped_temporal_split([*observations, later])

    def test_synthetic_fixture_passes_leakage_audit(self) -> None:
        observations = build_dataset(self.rows())
        report = audit_leakage(observations)

        self.assertTrue(report.ok)
        self.assertEqual(report.row_count, 15)

    def test_fixture_is_valid_json_lines(self) -> None:
        for line in SOURCE.read_text(encoding="utf-8").splitlines():
            self.assertIsInstance(json.loads(line), dict)


if __name__ == "__main__":
    unittest.main()
