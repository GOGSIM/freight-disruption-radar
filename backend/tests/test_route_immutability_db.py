"""W7 review regressions. Requires a DISPOSABLE, fully migrated DATABASE_URL.

A unique committed fixture is retained in that disposable DB so two connections
can test real publication and stale snapshots. Each attempted mutation rolls back.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import threading
import uuid

import pytest

from backend.app import db

pytestmark = pytest.mark.skipif(not db.is_configured(), reason='Requires migrated disposable DATABASE_URL')


@pytest.fixture(scope='module')
def graph():
    suffix = uuid.uuid4().hex[:12]
    label = 'w7-guard-' + suffix
    fixture = (Path(__file__).parents[2] / 'database/tests/od_routes_fixture.sql').read_text()
    fixture = fixture.replace('w7-native', label).replace('w7_native', 'w7_guard_' + suffix)
    with db.connect() as conn:
        conn.execute(fixture)
        release = conn.execute('SELECT id FROM meta.dataset_releases WHERE synthetic_key=%s',
                               (label + '-test',)).fetchone()['id']
        connectors = conn.execute('SELECT id,zone_id FROM core.zone_connectors '
                                  'WHERE network_release_id=%s ORDER BY road_node_id', (release,)).fetchall()
        # Unused alternatives and nodes must also be immutable after publication.
        conn.execute("INSERT INTO core.road_nodes SELECT 4,network_release_id,graph_version,'unused',geom "
                     'FROM core.road_nodes WHERE id=1 AND network_release_id=%s', (release,))
        conn.execute("INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom) SELECT 3,network_release_id,graph_version,'alternative',"
                     "1,3,road_class,300,geom FROM core.road_edges WHERE id=1 AND network_release_id=%s", (release,))
    return dict(release=release, version=label, origin=connectors[0], destination=connectors[1])


def insert_assignment(conn, graph, version='baseline', edges=(1, 2), distance=200):
    row = conn.execute('''INSERT INTO analytics.od_route_assignments
        (origin_zone_id,destination_zone_id,network_release_id,graph_version,
         origin_connector_id,destination_connector_id,assignment_version,status,distance_m)
        VALUES (%s,%s,%s,%s,%s,%s,%s,'ok',%s) RETURNING id''',
        (graph['origin']['zone_id'], graph['destination']['zone_id'], graph['release'],
         graph['version'], graph['origin']['id'], graph['destination']['id'], version, distance)).fetchone()
    for sequence, edge in enumerate(edges):
        conn.execute('INSERT INTO analytics.od_route_edges VALUES (%s,%s,%s,%s,%s)',
                     (row['id'],sequence,edge,graph['release'],graph['version']))
    return row['id']


@pytest.fixture(scope='module')
def saved(graph):
    with db.connect() as conn:
        route = insert_assignment(conn, graph)
    return route


@contextmanager
def rolled_back():
    with db.connect() as conn:
        try:
            yield conn
        finally:
            conn.rollback()


@pytest.mark.parametrize('table', ['road_nodes', 'road_edges', 'zone_connectors'])
@pytest.mark.parametrize('operation', ['insert', 'update', 'delete'])
def test_entire_snapshot_is_frozen(graph, saved, table, operation):
    release = graph['release']
    statements = {
        ('road_nodes','insert'): "INSERT INTO core.road_nodes SELECT 5,network_release_id,graph_version,'new',geom FROM core.road_nodes WHERE id=1 AND network_release_id=%s",
        ('road_edges','insert'): "INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom) SELECT 5,network_release_id,graph_version,'cheaper',1,3,road_class,1,geom FROM core.road_edges WHERE id=1 AND network_release_id=%s",
        ('zone_connectors','insert'): "INSERT INTO core.zone_connectors(zone_id,network_release_id,graph_version,road_node_id,method,connector_distance_m,status,validated) SELECT zone_id,network_release_id,graph_version,road_node_id,method,connector_distance_m,status,validated FROM core.zone_connectors WHERE network_release_id=%s LIMIT 1",
        ('road_nodes','update'): 'UPDATE core.road_nodes SET geom=ST_Translate(geom,0.1,0) WHERE id=4 AND network_release_id=%s',
        ('road_edges','update'): 'UPDATE core.road_edges SET length_m=1 WHERE id=3 AND network_release_id=%s',
        ('zone_connectors','update'): 'UPDATE core.zone_connectors SET validated=false WHERE network_release_id=%s',
        ('road_nodes','delete'): 'DELETE FROM core.road_nodes WHERE id=4 AND network_release_id=%s',
        ('road_edges','delete'): 'DELETE FROM core.road_edges WHERE id=3 AND network_release_id=%s',
        ('zone_connectors','delete'): 'DELETE FROM core.zone_connectors WHERE network_release_id=%s',
    }
    with rolled_back() as conn, pytest.raises(Exception, match='Graph snapshot is sealed'):
        conn.execute(statements[table,operation], (release,))


@pytest.mark.parametrize('sql', [
    'UPDATE analytics.od_route_assignments SET distance_m=300 WHERE id=%s',
    "UPDATE analytics.od_route_assignments SET assignment_version='renamed' WHERE id=%s",
    'DELETE FROM analytics.od_route_assignments WHERE id=%s',
    'DELETE FROM analytics.od_route_edges WHERE assignment_id=%s',
    'UPDATE analytics.od_route_edges SET edge_id=3 WHERE assignment_id=%s',
])
def test_existing_assignment_cannot_be_replaced(saved, sql):
    with rolled_back() as conn, pytest.raises(Exception, match='immutable; create a new assignment version'):
        conn.execute('SET CONSTRAINTS ALL DEFERRED')
        conn.execute(sql, (saved,))


def test_cannot_append_edges_after_creation_commits(graph, saved):
    with rolled_back() as conn, pytest.raises(Exception, match='assignment creation transaction'):
        conn.execute('INSERT INTO analytics.od_route_edges VALUES (%s,2,3,%s,%s)',
                     (saved,graph['release'],graph['version']))


@pytest.mark.parametrize('table', ['core.road_nodes','core.road_edges','core.zone_connectors',
                                   'analytics.od_route_assignments','analytics.od_route_edges',
                                   'analytics.route_graph_snapshots'])
def test_truncate_cannot_bypass_row_guards(saved, table):
    with rolled_back() as conn, pytest.raises(Exception, match='cannot be truncated'):
        conn.execute(f'TRUNCATE {table} CASCADE')


def test_snapshot_registry_cannot_be_reopened(graph, saved):
    with rolled_back() as conn, pytest.raises(Exception, match='cannot be renamed or reopened'):
        conn.execute('UPDATE analytics.route_graph_snapshots SET sealed=false WHERE network_release_id=%s',
                     (graph['release'],))
    with rolled_back() as conn, pytest.raises(Exception, match='cannot be deleted'):
        conn.execute('DELETE FROM analytics.route_graph_snapshots WHERE network_release_id=%s',
                     (graph['release'],))


def test_new_assignment_version_remains_possible(graph, saved):
    with rolled_back() as conn:
        route = insert_assignment(conn, graph, 'alternative-v2', edges=(3,), distance=300)
        conn.execute('SET CONSTRAINTS ALL IMMEDIATE')
        assert route != saved
        assert conn.execute('SELECT distance_m FROM analytics.od_route_assignments WHERE id=%s',
                            (saved,)).fetchone()['distance_m'] == 200


@pytest.mark.parametrize('edges,distance,message', [
    ((1,2),123,'distance differs'), ((2,1),200,'directed path'), ((),0,'different endpoints'),
])
def test_invalid_new_routes_still_rejected(graph, saved, edges, distance, message):
    with rolled_back() as conn, pytest.raises(Exception, match=message):
        insert_assignment(conn,graph,'invalid',edges,distance)
        conn.execute('SET CONSTRAINTS ALL IMMEDIATE')


def clone_open_graph(conn, graph, version):
    conn.execute('''INSERT INTO core.road_nodes SELECT id,network_release_id,%s,source_record_id,geom
        FROM core.road_nodes WHERE network_release_id=%s AND graph_version=%s''',
        (version,graph['release'],graph['version']))
    conn.execute('''INSERT INTO core.road_edges(id,network_release_id,graph_version,source_record_id,from_node_id,to_node_id,road_class,length_m,geom) SELECT id,network_release_id,%s,source_record_id,
        from_node_id,to_node_id,road_class,length_m,geom FROM core.road_edges
        WHERE network_release_id=%s AND graph_version=%s''', (version,graph['release'],graph['version']))
    connectors = conn.execute('''INSERT INTO core.zone_connectors
        (zone_id,network_release_id,graph_version,road_node_id,method,connector_distance_m,status,validated)
        SELECT zone_id,network_release_id,%s,road_node_id,method,connector_distance_m,status,validated
        FROM core.zone_connectors WHERE network_release_id=%s AND graph_version=%s
        ORDER BY road_node_id RETURNING id,zone_id''', (version,graph['release'],graph['version'])).fetchall()
    return {**graph, 'version':version, 'origin':connectors[0], 'destination':connectors[1]}


def test_open_graph_and_new_version_remain_editable(graph, saved):
    with rolled_back() as conn:
        other=clone_open_graph(conn,graph,'editable-'+uuid.uuid4().hex)
        conn.execute('UPDATE core.road_edges SET length_m=400 WHERE id=3 AND network_release_id=%s AND graph_version=%s',
                     (other['release'],other['version']))
        conn.execute('DELETE FROM core.road_nodes WHERE id=4 AND network_release_id=%s AND graph_version=%s',
                     (other['release'],other['version']))
        insert_assignment(conn,other)
        conn.execute('SET CONSTRAINTS ALL IMMEDIATE')


@pytest.mark.parametrize('isolation', ['READ COMMITTED', 'REPEATABLE READ'])
def test_concurrent_publication_rejects_graph_writer(graph, saved, isolation):
    import psycopg
    with db.connect() as seed:
        other=clone_open_graph(seed,graph,'race-'+uuid.uuid4().hex)
    started=threading.Event()
    release_publication=threading.Event()
    def publisher():
        with db.connect() as conn:
            insert_assignment(conn,other)
            started.set()
            assert release_publication.wait(10)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with rolled_back() as writer:
            writer.execute(f'SET TRANSACTION ISOLATION LEVEL {isolation}')
            writer.execute('SELECT count(*) FROM analytics.route_graph_snapshots')  # establish snapshot
            future=pool.submit(publisher)
            assert started.wait(10)
            # Publisher holds the registry row. Committing releases the writer;
            # RC sees sealed=true; RR must abort rather than use its stale view.
            release_publication.set()
            with pytest.raises((psycopg.errors.RaiseException, psycopg.errors.SerializationFailure)) as error:
                writer.execute('UPDATE core.road_edges SET length_m=1 WHERE id=3 AND network_release_id=%s AND graph_version=%s',
                               (other['release'],other['version']))
            assert error.value.sqlstate in ('P0001','40001')
        future.result(timeout=10)


@pytest.mark.parametrize('table', ['road_nodes', 'road_edges', 'zone_connectors'])
def test_cannot_move_rows_out_of_closed_snapshot(graph, saved, table):
    with rolled_back() as conn, pytest.raises(Exception, match='Graph snapshot is sealed'):
        conn.execute(f'UPDATE core.{table} SET graph_version=%s WHERE network_release_id=%s AND graph_version=%s',
                     ('move-target',graph['release'],graph['version']))


def test_cannot_move_rows_into_closed_snapshot(graph, saved):
    with rolled_back() as conn:
        other=clone_open_graph(conn,graph,'move-source-'+uuid.uuid4().hex)
        with pytest.raises(Exception, match='Graph snapshot is sealed'):
            conn.execute('UPDATE core.road_nodes SET graph_version=%s WHERE network_release_id=%s AND graph_version=%s',
                         (graph['version'],other['release'],other['version']))


def test_gap_in_new_path_is_rejected(graph, saved):
    with rolled_back() as conn, pytest.raises(Exception, match='contiguous from zero'):
        route = insert_assignment(conn,graph,'gap',edges=(),distance=200)
        conn.execute('INSERT INTO analytics.od_route_edges VALUES (%s,0,1,%s,%s),(%s,2,2,%s,%s)',
                     (route,graph['release'],graph['version'],route,graph['release'],graph['version']))
        conn.execute('SET CONSTRAINTS ALL IMMEDIATE')
