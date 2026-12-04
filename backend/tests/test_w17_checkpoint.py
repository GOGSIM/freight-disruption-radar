"""Application checkpoints must detect drift without importing SQL fixtures."""

import copy
import json
import re
import sys

import pytest

from scripts import week14_db_checkpoint as checkpoint


class Connection:
    def __init__(self):
        names = (
            'core.road_edges', 'core.hazard_geometries', 'core.freight_flows',
            'analytics.scenario_results', 'analytics.scenarios',
            'ml.prediction_batches', 'ml.risk_predictions', 'public.alembic_version',
            'analytics.od_route_assignments', 'analytics.od_route_edges',
            'analytics.hazard_road_impacts', 'analytics.mv_edge_freight_load',
            'meta.data_sources_id_seq',
        )
        self.rows = {name: [('saved-данные',)] for name in names}
        self.rows['meta.data_sources_id_seq'] = [('{"last_value":10,"is_called":true}',)]
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute(self, query, params=None):
        self.calls.append(str(query))
        if isinstance(query, str):
            if query.startswith('SELECT n.nspname'):
                return Result([(*name.split('.'), 'S' if name.endswith('_seq') else 'r')
                               for name in sorted(self.rows)])
            if query.startswith("SELECT 'constraint'"):
                return Result([('constraint', 'analytics', 'scenarios', 'guard', 'CHECK (true)')])
            if 'affected_roads' in query:
                return Result([(1,), (2,)])
            assert query.startswith('SET TRANSACTION'), query
            return Result([])
        identifier = re.search(r'FROM "([^"]+)"\."([^"]+)"', query.as_string())
        assert identifier is not None
        return Result(self.rows['.'.join(identifier.groups())])


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def __iter__(self):
        return iter(self.rows)


def test_application_has_distinct_format_without_fixture_oracle():
    connection = Connection()
    actual = checkpoint.snapshot(connection, profile='application')
    assert actual['format'] == 'w17-application-db-v1'
    assert 'affected_roads' not in actual
    assert not any('affected_roads' in call for call in connection.calls)
    fixture = checkpoint.snapshot(connection)
    assert fixture['format'] == 'week14-participant1-db-v1'
    assert fixture['affected_roads'] == [(1,), (2,)]
    assert set(fixture) == {'format', 'relations', 'definitions', 'affected_roads'}


@pytest.mark.parametrize('table', ['core.road_edges', 'analytics.scenarios',
                                  'analytics.scenario_results', 'ml.prediction_batches',
                                  'ml.risk_predictions', 'public.alembic_version'])
def test_application_rejects_empty_required_state(table):
    connection = Connection()
    connection.rows[table] = []
    with pytest.raises(ValueError, match=table):
        checkpoint.snapshot(connection, profile='application')


@pytest.mark.parametrize('drift', ['data', 'sequence', 'profile'])
def test_cli_verify_rejects_drift(tmp_path, monkeypatch, drift):
    connection = Connection()
    original = checkpoint.snapshot(connection, profile='application')
    path = tmp_path / 'checkpoint.json'
    path.write_text(json.dumps(original), encoding='utf-8')
    if drift == 'data':
        connection.rows['analytics.scenario_results'] = [('changed payload',)]
    elif drift == 'sequence':
        connection.rows['meta.data_sources_id_seq'] = [('{"last_value":11,"is_called":true}',)]
    else:
        changed = copy.deepcopy(original)
        changed['format'] = 'week14-participant1-db-v1'
        path.write_text(json.dumps(changed), encoding='utf-8')
    monkeypatch.setenv('WEEK14_DISPOSABLE_DB', '1')
    monkeypatch.setenv('WEEK14_DATABASE_URL', 'unused-test-connection')
    monkeypatch.setattr(checkpoint.psycopg, 'connect', lambda _: connection)
    monkeypatch.setattr(sys, 'argv', ['checkpoint', 'verify', '--profile', 'application',
                                    '--checkpoint', str(path)])
    with pytest.raises(ValueError, match='Restored rows'):
        checkpoint.main()
    assert path.read_text(encoding='utf-8')
    assert any('READ ONLY' in call for call in connection.calls)


def test_application_seed_rejected_before_database_connection(monkeypatch):
    monkeypatch.setenv('WEEK14_DISPOSABLE_DB', '1')
    monkeypatch.setattr(sys, 'argv', ['checkpoint', 'seed', '--profile', 'application'])
    monkeypatch.setattr(checkpoint.psycopg, 'connect', lambda _: pytest.fail('must not connect'))
    with pytest.raises(SystemExit) as error:
        checkpoint.main()
    assert error.value.code == 2
