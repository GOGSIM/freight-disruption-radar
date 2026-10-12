from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from etl.providers.hazards import HazardProvider, build_hazard_list

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml"


class HazardProviderTests(unittest.TestCase):
    def test_dev_mini_hazards_normalize_all_week_5_sources(self) -> None:
        provider = HazardProvider(MANIFEST)
        result = provider.run()

        self.assertTrue(result.validation.ok)
        self.assertEqual(result.extracted_count, 3)
        self.assertEqual(result.normalized_count, 3)
        self.assertEqual(
            {record.source for record in provider.normalized_records},
            {"noaa", "fema", "gdacs"},
        )
        self.assertEqual(
            {record.type for record in provider.normalized_records},
            {"flood", "storm"},
        )

    def test_hazard_list_export_matches_api_contract_shape(self) -> None:
        provider = HazardProvider(MANIFEST)
        result = provider.run()

        self.assertTrue(result.validation.ok)
        payload = build_hazard_list(provider.normalized_records)
        encoded = json.dumps(payload)

        self.assertIn("dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD", encoded)
        self.assertEqual(payload[-1]["type"], "flood")
        self.assertEqual(payload[-1]["geometry"]["type"], "Polygon")
        self.assertIsInstance(payload[-1]["start_at"], str)

    def test_invalid_source_stops_before_load(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.yaml"
            manifest.write_text(MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
            (root / "noaa_hazards.csv").write_text(
                "event_id,event_type,severity,start_at,end_at,min_lon,min_lat,max_lon\n"
                "bad,Flood,0.5,2026-09-15T00:00:00Z,,1,2,3\n",
                encoding="utf-8",
            )
            (root / "fema_disasters.csv").write_text(
                (ROOT / "data" / "sample" / "dev-mini" / "fema_disasters.csv").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )
            (root / "gdacs_alerts.json").write_text("[]", encoding="utf-8")

            provider = HazardProvider(manifest)
            result = provider.run()

            self.assertFalse(result.validation.ok)
            self.assertEqual(result.load.skipped_count, 0)

    def test_invalid_event_interval_stops_before_load(self) -> None:
        provider = HazardProvider(MANIFEST)
        raw_data = provider.extract()
        raw_data["noaa"][0]["end_at"] = "2026-09-14T00:00:00Z"

        result = provider.validate(raw_data)

        self.assertFalse(result.ok)
        self.assertIn("end_at must be later", result.issues[0].message)

    def test_invalid_gdacs_geometry_stops_before_load(self) -> None:
        provider = HazardProvider(MANIFEST)
        raw_data = provider.extract()
        raw_data["gdacs"][0]["geometry"]["coordinates"][0][0][0] = 181

        result = provider.validate(raw_data)

        self.assertFalse(result.ok)
        self.assertIn("WGS84", result.issues[0].message)


if __name__ == "__main__":
    unittest.main()
