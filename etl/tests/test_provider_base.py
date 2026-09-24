from __future__ import annotations

import unittest

from etl.providers.base import BaseProvider, LoadResult, ValidationIssue, ValidationResult


class FakeProvider(BaseProvider):
    def extract(self) -> list[dict[str, str]]:
        return [{"id": "one"}]

    def validate(self, raw_data):
        return ValidationResult()

    def normalize(self, raw_data):
        return [{"id": item["id"].upper()} for item in raw_data]

    def load(self, normalized_data):
        return LoadResult(inserted_count=len(normalized_data))


class FailingProvider(FakeProvider):
    def validate(self, raw_data):
        return ValidationResult(issues=[ValidationIssue(code="BAD_SOURCE", message="bad source")])


class ProviderBaseTests(unittest.TestCase):
    def test_provider_pipeline_success(self) -> None:
        result = FakeProvider(name="fake").run()

        self.assertEqual(result.provider, "fake")
        self.assertEqual(result.extracted_count, 1)
        self.assertEqual(result.normalized_count, 1)
        self.assertTrue(result.validation.ok)
        self.assertEqual(result.load.inserted_count, 1)

    def test_provider_pipeline_stops_on_validation_errors(self) -> None:
        result = FailingProvider(name="failing").run()

        self.assertFalse(result.validation.ok)
        self.assertEqual(result.load.inserted_count, 0)


if __name__ == "__main__":
    unittest.main()

