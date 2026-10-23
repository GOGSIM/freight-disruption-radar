"""Transactional native C++ -> database -> exposure check, requires migrated test DB."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app import db
from scripts.assign_od_routes import assign_routes


@pytest.mark.skipif(not db.is_configured(), reason='Requires migrated disposable DATABASE_URL')
def test_native_assignments_are_idempotent_and_exposure_deduplicates():
    pytest.importorskip('freight_router_py')
    with db.connect() as conn:
        try:
            conn.execute((Path(__file__).parents[2]/'database/tests/od_routes_fixture.sql').read_text())
            release=conn.execute("SELECT id FROM meta.dataset_releases WHERE synthetic_key='w7-native-test'").fetchone()['id']
            @contextmanager
            def shared_connection():
                yield conn
            with patch('scripts.assign_od_routes.connect',shared_connection):
                assert assign_routes(release,'w7-native','cpp-v1',release)==1
                assert assign_routes(release,'w7-native','cpp-v1',release)==1
            assert conn.execute("SELECT count(*) AS n FROM analytics.od_route_assignments WHERE assignment_version='cpp-v1' AND network_release_id=%s", (release,)).fetchone()['n']==1
            result=conn.execute("SELECT e.* FROM analytics.impact_runs r CROSS JOIN LATERAL "
                "analytics.freight_exposure(r.id,%s,'cpp-v1','2026-01-01','2027-01-01') e "
                "WHERE r.impact_version='native-v1' AND r.network_release_id=%s",(release,release)).fetchone()
            assert result['exposed_flows']==2
            assert result['exposed_tonnage']==150
            assert conn.execute("SELECT count(*) AS n FROM analytics.mv_edge_freight_load WHERE tonnage=150 AND network_release_id=%s", (release,)).fetchone()['n']==2
        finally:
            conn.rollback()
