"""Repeat-bootstrap identity regression on the disposable, bootstrapped application DB."""

import os

import psycopg
import pytest

from backend.app import db
from backend.bootstrap import EXPOSURE_PERIOD, seed_synthetic_freight

pytestmark = pytest.mark.skipif(
    os.getenv("WEEK8_DISPOSABLE_TEST_DB") != "1" or not db.is_configured(),
    reason="Requires the dedicated migrated/bootstrapped W17 application database",
)


def test_existing_freight_source_reuses_identity_without_consuming_sequence():
    with psycopg.connect(db.database_url()) as connection:
        source = connection.execute(
            "SELECT id FROM meta.data_sources WHERE code='dev-mini-freight'"
        ).fetchone()
        assert source is not None, "Run the application bootstrap before this regression"
        before = connection.execute(
            "SELECT last_value,is_called FROM meta.data_sources_id_seq"
        ).fetchone()
        releases = [
            seed_synthetic_freight(
                connection,
                release_key="dev-mini-freight-v2",
                period=EXPOSURE_PERIOD,
                temporal_scope="2026",
            )
            for _ in range(2)
        ]
        after = connection.execute(
            "SELECT last_value,is_called FROM meta.data_sources_id_seq"
        ).fetchone()
        assert releases[0] == releases[1]
        assert (
            connection.execute(
                "SELECT id FROM meta.data_sources WHERE code='dev-mini-freight'"
            ).fetchone()
            == source
        )
        assert before == after, "Reusing a source must not draw a possibly pinned identity"
