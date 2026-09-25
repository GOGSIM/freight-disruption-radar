from __future__ import annotations

import os
import unittest

from backend.app import db


@unittest.skipUnless(os.getenv("DATABASE_URL"), "DATABASE_URL is required for DB foundation tests")
class DatabaseFoundationTests(unittest.TestCase):
    def setUp(self) -> None:
        readiness = db.ready_status()
        if not readiness["ok"]:
            self.skipTest(f"Week 2 DB foundation is not ready: {readiness}")

    def test_transport_mode_road_is_seeded(self) -> None:
        row = db._fetch_one("select id, code, name from core.transport_modes where code = 'road'")

        self.assertEqual(row["id"], 1)
        self.assertEqual(row["code"], "road")

    def test_duplicate_transport_mode_code_is_rejected(self) -> None:
        with self.assertRaises(Exception):
            with db.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "insert into core.transport_modes (id, code, name) values (99, 'road', 'Duplicate')"
                    )

    def test_region_country_fk_is_rejected(self) -> None:
        with self.assertRaises(Exception):
            with db.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        insert into core.regions (id, country_id, coding_scheme, code, name)
                        values (99, 999999, 'demo', '01', 'Missing country')
                        """
                    )

    def test_synthetic_release_requires_synthetic_key(self) -> None:
        with self.assertRaises(Exception):
            with db.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "insert into meta.data_sources (id, code, name) values (90, 'test_source', 'Test source')"
                    )
                    cur.execute(
                        """
                        insert into meta.dataset_releases (
                            id,
                            source_id,
                            provenance_kind,
                            upstream_version,
                            spatial_scope,
                            temporal_scope,
                            schema_version
                        )
                        values (90, 90, 'synthetic', 'v1', 'test', 'test', 'v1')
                        """
                    )

    def test_external_release_requires_provenance(self) -> None:
        with self.assertRaises(Exception):
            with db.connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "insert into meta.data_sources (id, code, name) values (91, 'test_external', 'Test external')"
                    )
                    cur.execute(
                        """
                        insert into meta.dataset_releases (
                            id,
                            source_id,
                            provenance_kind,
                            upstream_version,
                            spatial_scope,
                            temporal_scope,
                            schema_version
                        )
                        values (91, 91, 'external', 'v1', 'test', 'test', 'v1')
                        """
                    )


if __name__ == "__main__":
    unittest.main()
