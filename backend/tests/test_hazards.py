from __future__ import annotations

import unittest
from datetime import UTC, datetime

from backend.app.hazards import filter_hazards, parse_bbox

HAZARDS = [
    {
        "id": "flood-1",
        "type": "flood",
        "start_at": "2026-09-15T12:00:00Z",
        "end_at": "2026-09-16T12:00:00Z",
        "geometry": {"type": "Point", "coordinates": [-95.37, 29.75]},
    }
]


class HazardFilterTests(unittest.TestCase):
    def test_type_filter_is_case_insensitive_and_trimmed(self) -> None:
        result = filter_hazards(HAZARDS, hazard_type="  FLOOD ")

        self.assertEqual([hazard["id"] for hazard in result], ["flood-1"])

    def test_time_filter_uses_interval_overlap(self) -> None:
        result = filter_hazards(
            HAZARDS,
            time_from=datetime(2026, 9, 16, 11, tzinfo=UTC),
            time_to=datetime(2026, 9, 17, tzinfo=UTC),
        )

        self.assertEqual([hazard["id"] for hazard in result], ["flood-1"])

    def test_open_ended_event_remains_active_for_later_queries(self) -> None:
        open_ended = [{**HAZARDS[0], "end_at": None}]

        result = filter_hazards(
            open_ended,
            time_from=datetime(2026, 9, 20, tzinfo=UTC),
        )

        self.assertEqual([hazard["id"] for hazard in result], ["flood-1"])

    def test_reversed_time_range_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "time_from"):
            filter_hazards(
                HAZARDS,
                time_from=datetime(2026, 9, 17, tzinfo=UTC),
                time_to=datetime(2026, 9, 16, tzinfo=UTC),
            )

    def test_non_finite_bbox_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite"):
            parse_bbox("nan,29,-95,30")

    def test_out_of_range_geometry_is_rejected_during_bbox_filtering(self) -> None:
        invalid = [{**HAZARDS[0], "geometry": {"type": "Point", "coordinates": [181, 0]}}]

        with self.assertRaisesRegex(ValueError, "WGS84"):
            filter_hazards(invalid, bbox="-180,-90,180,90")

    def test_short_polygon_ring_is_rejected_during_bbox_filtering(self) -> None:
        invalid = [
            {
                **HAZARDS[0],
                "geometry": {"type": "Polygon", "coordinates": [[[-95, 29]]]},
            }
        ]

        with self.assertRaisesRegex(ValueError, "at least 4"):
            filter_hazards(invalid, bbox="-180,-90,180,90")


if __name__ == "__main__":
    unittest.main()
