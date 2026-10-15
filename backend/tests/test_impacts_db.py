"""Run against an Alembic-migrated disposable PostGIS database."""
import os
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app import db
from backend.app.schemas import ImpactSummary

pytestmark = pytest.mark.skipif(not os.getenv('DATABASE_URL'), reason='Requires migrated test DB')


def test_saved_impact_summaries_match_actual_postgis_results():
    tests = Path(__file__).resolve().parents[2] / 'database/tests'
    def expand(path):
        parts = []
        for line in path.read_text().splitlines():
            if line.startswith('\\ir '):
                parts.append(expand(path.parent / line[4:]))
            elif not line.startswith('\\') and line.strip() not in ('BEGIN;', 'ROLLBACK;'):
                parts.append(line)
        return '\n'.join(parts)
    with db.connect() as conn:
        try:
            conn.execute(expand(tests / 'migrated_impacts.sql'))
            @contextmanager
            def same_connection():
                yield conn
            with patch('backend.app.db.connect', same_connection):
                rows = db.list_impacts()
            own = {r['impact_version']: ImpactSummary.model_validate(r) for r in rows
                   if r['impact_version'] in ('test-near', 'test-intersects')}
            assert own['test-near'].affected_edges == 0
            assert own['test-near'].length_m == 0
            assert own['test-intersects'].affected_edges == 1
            assert own['test-intersects'].length_m == 100
        finally:
            conn.rollback()
