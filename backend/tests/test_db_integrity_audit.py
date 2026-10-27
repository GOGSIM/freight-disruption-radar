import os
from uuid import uuid4

import pytest

psycopg = pytest.importorskip("psycopg")
from psycopg.rows import dict_row

from scripts.audit_db_integrity import audit_database, inspect_connection


pytestmark = pytest.mark.skipif(not os.environ.get('DATABASE_URL'), reason='Requires disposable migrated DB')


@pytest.fixture
def conn():
    url = os.environ['DATABASE_URL'].replace('postgresql+psycopg://', 'postgresql://', 1)
    with psycopg.connect(url, row_factory=dict_row) as connection:
        try:
            yield connection
        finally:
            connection.rollback()


def codes(report):
    return {f['code'] for f in report['findings']}


def test_w7_guards_are_present(conn):
    report = inspect_connection(conn)
    assert report['ok'], report['findings']
    assert len(report['inventory']['tables']) >= 20


def test_disabled_guard_is_detected(conn):
    conn.execute('ALTER TABLE core.road_nodes DISABLE TRIGGER od_node_immutable')
    assert 'missing_or_inactive_route_guards' in codes(inspect_connection(conn))


def test_disabled_fk_trigger_is_detected(conn):
    conn.execute('ALTER TABLE core.freight_flows DISABLE TRIGGER ALL')
    assert 'inactive_constraint_triggers' in codes(inspect_connection(conn))


def test_missing_table_is_detected(conn):
    conn.execute('ALTER TABLE core.regions RENAME TO regions_audit_test')
    assert 'missing_tables' in codes(inspect_connection(conn))


def test_unvalidated_constraint_is_detected(conn):
    conn.execute('ALTER TABLE core.countries ADD CONSTRAINT audit_name CHECK (length(name)>1) NOT VALID')
    assert 'unvalidated_constraints' in codes(inspect_connection(conn))


def test_composite_index_prefix_covers_origin(conn):
    findings = inspect_connection(conn)['findings']
    uncovered = [r for f in findings if f['code'] == 'foreign_keys_without_full_index' for r in f['items']]
    assert not any(r['table_name'] == 'core.freight_flows'
                   and r['definition'].startswith('FOREIGN KEY (origin_zone_id)') for r in uncovered)


def test_partial_index_does_not_cover_all_fk_rows(conn):
    conn.execute('DROP INDEX core.ix_freight_flows_destination')
    conn.execute('CREATE INDEX audit_partial ON core.freight_flows(destination_zone_id) WHERE tonnage>0')
    findings = inspect_connection(conn)['findings']
    uncovered = [r for f in findings if f['code'] == 'foreign_keys_without_full_index' for r in f['items']]
    assert any(r['table_name'] == 'core.freight_flows'
               and r['definition'].startswith('FOREIGN KEY (destination_zone_id)') for r in uncovered)


def source(conn):
    return conn.execute("INSERT INTO meta.data_sources(code,name) VALUES (%s,'Audit test') RETURNING id",
                        ('audit-' + uuid4().hex,)).fetchone()['id']


def test_duplicate_external_artifact_is_rejected(conn):
    source_id = source(conn)
    statement = """INSERT INTO meta.dataset_releases
            (source_id,provenance_kind,upstream_version,retrieved_at,source_url,sha256,file_size,
             spatial_scope,temporal_scope,schema_version)
            VALUES (%s,'external','v1',now(),'https://example.invalid',%s,1,'test','2026','v1')
        """
    conn.execute(statement, (source_id, '0' * 64))
    conn.execute(statement, (source_id, '1' * 64))
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(statement, (source_id, '0' * 64))


def test_out_of_range_zone_is_rejected(conn):
    release = conn.execute("""INSERT INTO meta.dataset_releases
        (source_id,provenance_kind,upstream_version,synthetic_key,spatial_scope,temporal_scope,schema_version)
        VALUES (%s,'synthetic','v1',%s,'test','2026','v1') RETURNING id
    """, (source(conn), uuid4().hex)).fetchone()['id']
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("""INSERT INTO core.freight_zones(source_release_id,source_record_id,name,geom)
        VALUES (%s,'outside','Outside',ST_GeomFromText(
        'MULTIPOLYGON(((181 0,182 0,182 1,181 1,181 0)))',4326))
    """, (release,))


def test_audit_connection_forbids_writes(monkeypatch):
    def attempt_write(conn):
        assert conn.execute('SHOW transaction_read_only').fetchone()['transaction_read_only'] == 'on'
        conn.execute("INSERT INTO core.countries(id,code,name) VALUES (-8001,'ZZ','Audit')")

    monkeypatch.setattr('scripts.audit_db_integrity.inspect_connection', attempt_write)
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        audit_database(os.environ['DATABASE_URL'])


def test_duplicate_synthetic_release_keys_are_reported_without_index(conn):
    conn.execute('DROP INDEX meta.uq_dataset_releases_synthetic_key')
    first, second = source(conn), source(conn)
    statement = """INSERT INTO meta.dataset_releases
        (source_id,provenance_kind,upstream_version,synthetic_key,spatial_scope,temporal_scope,schema_version)
        VALUES (%s,'synthetic',%s,'same-key','test','2026','v1')"""
    conn.execute(statement, (first, 'v1'))
    conn.execute(statement, (second, 'v1'))
    assert 'duplicate_synthetic_releases' not in codes(inspect_connection(conn))
    conn.execute(statement, (first, 'v2'))
    report = inspect_connection(conn)
    assert not report['ok']
    finding = next(f for f in report['findings'] if f['code'] == 'duplicate_synthetic_releases')
    assert finding['severity'] == 'error'
    assert finding['items'] == [dict(source_id=first, synthetic_key='same-key', count=2)]
