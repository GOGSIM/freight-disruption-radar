import os
from pathlib import Path
from uuid import uuid4

import pytest

psycopg = pytest.importorskip('psycopg')
ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def db():
    url = os.environ.get('WEEK14_DATABASE_URL')
    if not url:
        pytest.skip('WEEK14_DATABASE_URL requires a disposable migrated PostGIS database')
    if os.environ.get('WEEK14_DISPOSABLE_DB') != '1':
        pytest.fail('Set WEEK14_DISPOSABLE_DB=1 for the dedicated test database')
    name = 'w14-' + uuid4().hex
    with psycopg.connect(url) as connection:
        try:
            seed = (ROOT / 'database/tests/od_routes_fixture.sql').read_text()
            seed = seed.replace('w7-native', name).replace('w7_native', name.replace('-', '_'))
            connection.execute(seed)
            release = connection.execute(
                'SELECT network_release_id FROM core.road_edges WHERE graph_version=%s LIMIT 1',
                (name,),
            ).fetchone()[0]
            hazard = connection.execute(
                'SELECT id FROM core.hazard_events WHERE source_release_id=%s', (release,)
            ).fetchone()[0]
            yield connection, name, release, hazard
        finally:
            connection.rollback()


@pytest.mark.parametrize('field,value,state,constraint', [
    ('id', 1, '23505', 'pk_road_edges'),
    ('graph_version', 'other-graph', '23503', 'fk_road_edges_from'),
    ('length_m', 0, '23514', 'ck_road_edges_length'),
    ('length_m', -1, '23514', 'ck_road_edges_length'),
    ('length_m', float('nan'), '23514', 'ck_road_edges_length'),
    ('length_m', float('inf'), '23514', 'ck_road_edges_length'),
    ('from_node_id', -1, '23503', 'fk_road_edges_from'),
    ('to_node_id', -1, '23503', 'fk_road_edges_to'),
    ('geom', 'SRID=4326;LINESTRING EMPTY', '23514', 'ck_road_edges_geom'),
    ('geom', 'SRID=4326;LINESTRING(181 0,182 1)', '23514', 'ck_road_edges_geom'),
    ('geom', 'SRID=3857;LINESTRING(0 0,1 1)', '22023', None),
    ('geom', 'SRID=4326;POINT(0 0)', '22023', None),
    ('source_record_id', '1', '23505', 'uq_road_edges_source'),
])
def test_invalid_edge_is_rejected_by_expected_constraint(db, field, value, state, constraint):
    connection, graph, release, _ = db
    values = dict(id=99, network_release_id=release, graph_version=graph,
                  source_record_id='new', from_node_id=1, to_node_id=2, road_class='test',
                  length_m=100, geom='SRID=4326;LINESTRING(0.5 1,1.5 1)')
    values[field] = value
    from psycopg import sql
    query = sql.SQL('INSERT INTO core.road_edges ({}) VALUES ({})').format(
        sql.SQL(',').join(map(sql.Identifier, values)),
        sql.SQL(',').join(sql.Placeholder() for _ in values),
    )
    with pytest.raises(psycopg.Error) as error, connection.transaction():
        connection.execute(query, tuple(values.values()))
    assert error.value.sqlstate == state
    if constraint:
        assert error.value.diag.constraint_name == constraint
    assert connection.execute('SELECT count(*) FROM core.road_edges WHERE graph_version=%s',
                              (graph,)).fetchone()[0] == 2


@pytest.mark.parametrize('geometry', [
    'SRID=4326;POLYGON EMPTY',
    'SRID=4326;POLYGON((0 0,1 1,1 0,0 1,0 0))',
    'SRID=4326;POINT(0 91)',
])
def test_invalid_hazard_geometry(db, geometry):
    connection, _, release, hazard = db
    with pytest.raises(psycopg.errors.CheckViolation) as error, connection.transaction():
        connection.execute(
            "INSERT INTO core.hazard_geometries "
            "(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence) "
            "VALUES (%s,'invalid',%s,%s,'fixture',1)", (hazard, release, geometry),
        )
    assert error.value.diag.constraint_name == 'ck_hazard_geometries_geom'


def test_duplicate_geometry_and_missing_hazard(db):
    connection, _, release, hazard = db
    for target, key, state in [(hazard, 'test', '23505'), (-1, 'absent', '23503')]:
        with pytest.raises(psycopg.Error) as error, connection.transaction():
            connection.execute(
                "INSERT INTO core.hazard_geometries "
                "(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence) "
                "VALUES (%s,%s,%s,ST_SetSRID(ST_MakePoint(1,1),4326),'fixture',1)",
                (target, key, release),
            )
        assert error.value.sqlstate == state


def test_actual_affected_roads_overlaps_and_cached_plans(db):
    connection, graph, release, hazard = db
    connection.execute(
        "INSERT INTO core.hazard_geometries "
        "(hazard_id,geometry_key,source_release_id,geom,geometry_method,confidence) "
        "SELECT hazard_id,'overlap',source_release_id,geom,geometry_method,confidence "
        "FROM core.hazard_geometries WHERE hazard_id=%s", (hazard,),
    )
    reference = None
    for mode in ('auto', 'force_custom_plan', 'force_generic_plan'):
        connection.execute('SET LOCAL plan_cache_mode=' + mode)
        for method in ('intersects', 'dwithin'):
            for _ in range(8):
                rows = connection.execute(
                    'SELECT * FROM analytics.affected_roads(%s,%s,%s,%s,0)',
                    (hazard, release, graph, method),
                ).fetchall()
                assert [row[0] for row in rows] == [1, 2]
                assert all(row[2:] == (100, 0) for row in rows)
                reference = rows if reference is None else reference
                assert rows == reference


def test_duplicate_freight_record_is_scoped_to_release(db):
    connection, _, release, _ = db
    with pytest.raises(psycopg.errors.UniqueViolation), connection.transaction():
        connection.execute(
            'INSERT INTO core.freight_flows (source_release_id,source_record_id,origin_zone_id,'
            'destination_zone_id,commodity_id,transport_mode_id,period_start,period_end,tonnage) '
            'SELECT source_release_id,source_record_id,origin_zone_id,destination_zone_id,'
            'commodity_id,transport_mode_id,period_start,period_end,tonnage '
            'FROM core.freight_flows WHERE source_release_id=%s', (release,),
        )
    assert connection.execute(
        'SELECT sum(tonnage),count(monetary_value) FROM core.freight_flows '
        'WHERE source_release_id=%s', (release,),
    ).fetchone() == (150, 0)


def test_published_graph_and_scenario_reject_mutations(db):
    connection, graph, _, _ = db
    scenario, result = str(uuid4()), str(uuid4())
    seed = (ROOT / 'database/tests/week14/restore-fixture.sql').read_text()
    connection.execute(seed.replace('w7-native', graph)
                       .replace('00000000-0000-4000-8000-000000000014', scenario)
                       .replace('00000000-0000-4000-8000-000000000015', result))
    for query, params, message in [
        ('UPDATE core.road_edges SET length_m=101 WHERE graph_version=%s',
         (graph,), 'sealed'),
        ('DELETE FROM analytics.scenarios WHERE id=%s', (scenario,), 'immutable'),
        ('DELETE FROM analytics.scenario_results WHERE id=%s', (result,), 'immutable'),
    ]:
        with pytest.raises(psycopg.errors.RaiseException, match=message), connection.transaction():
            connection.execute(query, params)


def test_edge_identity_is_scoped_to_graph(db):
    connection, graph, release, _ = db
    other = graph + '-other'
    connection.execute(
        'INSERT INTO core.road_nodes(id,network_release_id,graph_version,source_record_id,geom) '
        'SELECT id,network_release_id,%s,source_record_id,geom FROM core.road_nodes '
        'WHERE network_release_id=%s AND graph_version=%s', (other, release, graph),
    )
    connection.execute(
        'INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,'
        'from_node_id,to_node_id,road_class,length_m,geom) '
        'SELECT id,network_release_id,%s,source_record_id,from_node_id,to_node_id,road_class,'
        'length_m,geom FROM core.road_edges WHERE network_release_id=%s AND graph_version=%s',
        (other, release, graph),
    )
    assert connection.execute(
        'SELECT count(*) FROM core.road_edges WHERE network_release_id=%s', (release,)
    ).fetchone()[0] == 4
