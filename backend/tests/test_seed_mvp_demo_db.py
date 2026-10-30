import os
import subprocess
import sys
from datetime import date
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit, urlunsplit

import pytest

psycopg = pytest.importorskip('psycopg')
from psycopg import sql

from backend.app import db
from scripts import seed_mvp_demo

pytestmark = pytest.mark.skipif(not db.is_configured(), reason='Requires disposable PostgreSQL')
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def empty_database(monkeypatch):
    admin_url = db.database_url()
    name = 'seed_atomic_' + uuid4().hex
    with psycopg.connect(admin_url, autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        try:
            url = urlunsplit(urlsplit(admin_url)._replace(path='/'+name))
            monkeypatch.setenv('DATABASE_URL', url)
            monkeypatch.setenv('ALEMBIC_DATABASE_URL', url)
            subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'],
                           cwd=ROOT, check=True)
            yield
        finally:
            admin.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(name)))


@pytest.mark.parametrize('failure', ['native_import', 'after_assignment'])
def test_failed_seed_rolls_back_and_can_be_retried(empty_database, monkeypatch, failure):
    pytest.importorskip('freight_router_py')
    start, end = date(2026, 1, 1), date(2027, 1, 1)
    original = seed_mvp_demo.assign_routes

    def fail_after_assignment(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError('Injected failure after route assignment')

    with monkeypatch.context() as patch:
        if failure == 'native_import':
            patch.setitem(sys.modules, 'freight_router_py', None)
            error = ModuleNotFoundError
        else:
            patch.setattr(seed_mvp_demo, 'assign_routes', fail_after_assignment)
            error = RuntimeError
        with pytest.raises(error):
            seed_mvp_demo.seed(start, end)

    tables = ('meta.dataset_releases', 'core.road_nodes', 'core.road_edges',
              'core.freight_zones', 'core.zone_connectors', 'core.freight_flows',
              'core.hazard_events', 'core.hazard_geometries', 'analytics.impact_runs',
              'analytics.hazard_road_impacts', 'analytics.od_route_assignments',
              'analytics.od_route_edges', 'analytics.route_graph_snapshots',
              'analytics.mv_edge_freight_load')
    with db.connect() as conn:
        for table in tables:
            query = sql.SQL('SELECT count(*) AS n FROM {}').format(sql.Identifier(*table.split('.')))
            assert conn.execute(query).fetchone()['n'] == 0, table

    seed_mvp_demo.seed(start, end)
    with db.connect() as conn:
        assert conn.execute('SELECT count(*) AS n FROM analytics.od_route_assignments').fetchone()['n'] > 0
        assert conn.execute('SELECT count(*) AS n FROM analytics.mv_edge_freight_load').fetchone()['n'] > 0
    with pytest.raises(ValueError, match='empty database'):
        seed_mvp_demo.seed(start, end)
