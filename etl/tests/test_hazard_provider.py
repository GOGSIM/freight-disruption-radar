from __future__ import annotations

import json
from math import inf, nan
from pathlib import Path
import tempfile
import unittest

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

    def test_validation_rejects_end_before_start(self) -> None:
        provider = HazardProvider(MANIFEST)
        raw_data = provider.extract()
        raw_data["noaa"][0]["end_at"] = "2026-09-15T11:59:59Z"

        result = provider.validate(raw_data)

        self.assertFalse(result.ok)
        self.assertEqual(result.issues[0].code, "NOAA_HAZARD_INVALID")
        self.assertIn(
            "end_at must be greater than or equal to start_at",
            result.issues[0].message,
        )

    def test_validation_accepts_equal_start_and_end(self) -> None:
        provider = HazardProvider(MANIFEST)
        raw_data = provider.extract()
        raw_data["noaa"][0]["end_at"] = raw_data["noaa"][0]["start_at"]

        result = provider.validate(raw_data)

        self.assertTrue(result.ok)

    def test_validation_rejects_source_coordinates_outside_wgs84(self) -> None:
        cases = (
            ("noaa", "min_lon", "-180.1", "NOAA_HAZARD_INVALID"),
            ("noaa", "max_lat", "90.1", "NOAA_HAZARD_INVALID"),
            ("fema", "longitude", "180.1", "FEMA_HAZARD_INVALID"),
            ("fema", "latitude", "-90.1", "FEMA_HAZARD_INVALID"),
        )

        for source, field, value, expected_code in cases:
            with self.subTest(source=source, field=field):
                provider = HazardProvider(MANIFEST)
                raw_data = provider.extract()
                raw_data[source][0][field] = value

                result = provider.validate(raw_data)

                self.assertFalse(result.ok)
                self.assertEqual(result.issues[0].code, expected_code)

    def test_validation_rejects_invalid_hazard_geometry(self) -> None:
        invalid_geometries = {
            "unsupported type": {
                "type": "GeometryCollection",
                "geometries": [],
            },
            "malformed point": {
                "type": "Point",
                "coordinates": [-95.4],
            },
            "short line": {
                "type": "LineString",
                "coordinates": [[-95.4, 29.7]],
            },
            "non-finite coordinate": {
                "type": "Point",
                "coordinates": [nan, 29.7],
            },
            "infinite coordinate": {
                "type": "Point",
                "coordinates": [-95.4, inf],
            },
            "longitude outside WGS84": {
                "type": "Point",
                "coordinates": [180.1, 29.7],
            },
            "latitude outside WGS84": {
                "type": "Point",
                "coordinates": [-95.4, -90.1],
            },
            "unclosed polygon ring": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [-95.5, 29.6],
                        [-95.2, 29.6],
                        [-95.2, 29.9],
                        [-95.5, 29.9],
                    ]
                ],
            },
            "empty multipolygon": {
                "type": "MultiPolygon",
                "coordinates": [],
            },
        }

        for case, geometry in invalid_geometries.items():
            with self.subTest(case=case):
                provider = HazardProvider(MANIFEST)
                raw_data = provider.extract()
                raw_data["gdacs"][0]["geometry"] = geometry

                result = provider.validate(raw_data)

                self.assertFalse(result.ok)
                self.assertEqual(result.issues[0].code, "GDACS_HAZARD_INVALID")

    def test_validation_accepts_supported_hazard_geometries(self) -> None:
        supported_geometries = [
            {"type": "Point", "coordinates": [-95.4, 29.7]},
            {
                "type": "LineString",
                "coordinates": [[-95.4, 29.7], [-95.3, 29.8]],
            },
            {
                "type": "Polygon",
                "coordinates": [
                    [
                        [-95.5, 29.6],
                        [-95.2, 29.6],
                        [-95.2, 29.9],
                        [-95.5, 29.6],
                    ]
                ],
            },
            {
                "type": "MultiPolygon",
                "coordinates": [
                    [
                        [
                            [-95.5, 29.6],
                            [-95.2, 29.6],
                            [-95.2, 29.9],
                            [-95.5, 29.6],
                        ]
                    ]
                ],
            },
        ]

        for geometry in supported_geometries:
            with self.subTest(geometry_type=geometry["type"]):
                provider = HazardProvider(MANIFEST)
                raw_data = provider.extract()
                raw_data["gdacs"][0]["geometry"] = geometry

                result = provider.validate(raw_data)

                self.assertTrue(result.ok)


if __name__ == "__main__":
    unittest.main()
