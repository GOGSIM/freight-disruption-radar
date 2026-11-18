import json
import os
from pathlib import Path

import pytest

URL = os.environ.get('WEEK15_DATABASE_URL')
if not URL:
    pytest.skip('WEEK15_DATABASE_URL is required', allow_module_level=True)

import psycopg
from psycopg.rows import dict_row

from scripts.export_db_docs import catalog, render


ROOT = Path(__file__).resolve().parents[3]


def test_documentation_matches_installed_schema():
    with psycopg.connect(URL, row_factory=dict_row) as connection:
        actual = catalog(connection)
    expected = json.loads((ROOT / 'database/docs/week-15-schema.json').read_text(encoding='utf-8'))
    assert actual == expected
    dictionary, diagram = render(actual)
    assert dictionary == (ROOT / 'database/docs/week-15-data-dictionary.md').read_text(encoding='utf-8')
    assert diagram == (ROOT / 'docs/er/er-week-15.mmd').read_text(encoding='utf-8')


def test_sql_appendix_runs_on_nonempty_fixture():
    with psycopg.connect(URL, autocommit=True) as connection:
        cursor = connection.execute((ROOT / 'database/queries/week15-demo.sql').read_text(encoding='utf-8'))
        results = []
        while True:
            if cursor.description:
                results.append(cursor.fetchall())
            if not cursor.nextset():
                break
        assert len(results) == 9
        assert results[0] == [('202611160001',)]
        assert all(results[index] for index in range(1, 8))
        assert results[8] == []


def test_actual_spatial_call_returns_unique_fixture_edges():
    with psycopg.connect(URL) as connection:
        connection.execute('SET TRANSACTION READ ONLY')
        hazard_id = connection.execute(
            "SELECT id FROM core.hazard_events WHERE source_record_id='w7-native'"
        ).fetchone()[0]
        network_release_id, graph_version = connection.execute(
            "SELECT DISTINCT network_release_id,graph_version FROM core.road_nodes "
            "WHERE graph_version='w7-native'"
        ).fetchone()
        for method, radius in [('intersects', 0), ('dwithin', 100)]:
            rows = connection.execute(
                'SELECT edge_id FROM analytics.affected_roads(%s,%s,%s,%s,%s)',
                (hazard_id, network_release_id, graph_version, method, radius),
            ).fetchall()
            assert rows == [(1,), (2,)]
