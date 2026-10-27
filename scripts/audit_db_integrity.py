from __future__ import annotations

import json
import os
from pathlib import Path
import sys

import psycopg
from psycopg.rows import dict_row


TABLES = (
    'meta.data_sources', 'meta.dataset_releases', 'core.countries', 'core.regions',
    'core.commodities', 'core.transport_modes', 'core.freight_zones',
    'core.road_nodes', 'core.road_edges', 'core.zone_connectors',
    'core.hazard_types', 'core.hazard_events', 'core.hazard_geometries',
    'core.commodity_mappings', 'core.freight_flows', 'analytics.impact_runs',
    'analytics.hazard_road_impacts', 'analytics.od_route_assignments',
    'analytics.od_route_edges', 'analytics.route_graph_snapshots',
)

GUARDS = {
    ('core.road_nodes', 'od_node_immutable'): 'guard_graph_snapshot',
    ('core.road_edges', 'od_edge_immutable'): 'guard_graph_snapshot',
    ('core.zone_connectors', 'od_connector_immutable'): 'guard_graph_snapshot',
    ('analytics.od_route_assignments', 'od_assignment_immutable'): 'guard_assignment',
    ('analytics.od_route_edges', 'od_route_edges_immutable'): 'guard_assignment_edges',
    ('analytics.route_graph_snapshots', 'snapshot_registry_immutable'): 'guard_snapshot_registry',
    ('analytics.od_route_assignments', 'od_assignment_valid'): 'check_od_route',
    ('analytics.od_route_edges', 'od_edges_valid'): 'check_od_route',
}
for table in ('core.road_nodes', 'core.road_edges', 'core.zone_connectors',
              'analytics.od_route_assignments', 'analytics.od_route_edges',
              'analytics.route_graph_snapshots'):
    GUARDS[table, 'od_no_truncate'] = 'reject_route_truncate'


def inspect_connection(conn):
    findings = []

    def record(code, severity, rows):
        if rows:
            findings.append({'code': code, 'severity': severity, 'items': rows})

    tables = conn.execute("""
        SELECT n.nspname || '.' || c.relname AS name, c.oid
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname IN ('meta','core','analytics') AND c.relkind IN ('r','p')
        ORDER BY name
    """).fetchall()
    names = {row['name'] for row in tables}
    record('missing_tables', 'error', sorted(set(TABLES) - names))
    constraints = conn.execute("""
        SELECT n.nspname || '.' || t.relname AS table_name, c.conname AS name,
               c.contype AS kind, c.convalidated AS validated,
               pg_get_constraintdef(c.oid) AS definition
        FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid
        JOIN pg_namespace n ON n.oid=t.relnamespace
        WHERE n.nspname IN ('meta','core','analytics')
        ORDER BY table_name, name
    """).fetchall()
    record('unvalidated_constraints', 'error', [c for c in constraints if not c['validated']])
    record('inactive_constraint_triggers', 'error', conn.execute("""
        SELECT n.nspname || '.' || c.relname AS table_name, t.tgname AS name
        FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname IN ('meta','core','analytics')
          AND t.tgisinternal AND t.tgenabled NOT IN ('O','A')
        ORDER BY table_name, name
    """).fetchall())
    primary_keys = {c['table_name'] for c in constraints if c['kind'] == 'p'}
    record('missing_primary_keys', 'error', sorted(names - primary_keys))
    triggers = conn.execute("""
        SELECT n.nspname || '.' || c.relname AS table_name, t.tgname AS name,
               t.tgenabled AS enabled, pn.nspname AS function_schema,
               p.proname AS function_name
        FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_proc p ON p.oid=t.tgfoid
        JOIN pg_namespace pn ON pn.oid=p.pronamespace
        WHERE n.nspname IN ('meta','core','analytics') AND NOT t.tgisinternal
        ORDER BY table_name, name
    """).fetchall()
    guards = {(t['table_name'], t['name']): t for t in triggers}
    record('missing_or_inactive_route_guards', 'error', [
        {'table': table, 'trigger': name, 'expected_function': function}
        for (table, name), function in GUARDS.items()
        if (table, name) not in guards
        or guards[table, name]['enabled'] not in ('O', 'A')
        or guards[table, name]['function_schema'] != 'analytics'
        or guards[table, name]['function_name'] != function
    ])
    record('foreign_keys_without_full_index', 'warning', conn.execute("""
        SELECT n.nspname || '.' || t.relname AS table_name, c.conname AS name,
               pg_get_constraintdef(c.oid) AS definition
        FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid
        JOIN pg_namespace n ON n.oid=t.relnamespace
        WHERE c.contype='f' AND n.nspname IN ('meta','core','analytics')
          AND NOT EXISTS (
            SELECT 1 FROM pg_index i JOIN pg_class ix ON ix.oid=i.indexrelid
            JOIN pg_am am ON am.oid=ix.relam
            WHERE i.indrelid=c.conrelid AND i.indisvalid AND i.indisready
              AND i.indpred IS NULL AND am.amname='btree'
              AND i.indnkeyatts >= cardinality(c.conkey)
              AND ARRAY(SELECT k FROM unnest(i.indkey) WITH ORDINALITY AS a(k,pos)
                        WHERE pos <= cardinality(c.conkey) ORDER BY k)
                  = ARRAY(SELECT k FROM unnest(c.conkey) AS a(k) ORDER BY k)
          ) ORDER BY table_name, name
    """).fetchall())
    record('invalid_indexes', 'error', conn.execute("""
        SELECT n.nspname || '.' || c.relname AS name
        FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname IN ('meta','core','analytics') AND (NOT i.indisvalid OR NOT i.indisready)
        ORDER BY name
    """).fetchall())
    if 'meta.dataset_releases' in names:
        record('duplicate_external_releases', 'error', conn.execute("""
            SELECT source_id, upstream_version, sha256, count(*) AS count
            FROM meta.dataset_releases WHERE provenance_kind='external'
            GROUP BY source_id, upstream_version, sha256 HAVING count(*) > 1
            ORDER BY source_id, upstream_version, sha256
        """).fetchall())
        record('duplicate_synthetic_releases', 'error', conn.execute("""
            SELECT source_id, synthetic_key, count(*) AS count
            FROM meta.dataset_releases WHERE provenance_kind='synthetic'
            GROUP BY source_id, synthetic_key HAVING count(*) > 1
            ORDER BY source_id, synthetic_key
        """).fetchall())
    if 'core.freight_zones' in names:
        record('freight_zones_outside_wgs84', 'error', conn.execute("""
            SELECT id FROM core.freight_zones
            WHERE NOT (ST_XMin(Box3D(geom)) >= -180 AND ST_XMax(Box3D(geom)) <= 180
                AND ST_YMin(Box3D(geom)) >= -90 AND ST_YMax(Box3D(geom)) <= 90)
            ORDER BY id
        """).fetchall())
    if {'analytics.od_route_assignments', 'analytics.route_graph_snapshots'} <= names:
        record('assignments_without_sealed_snapshot', 'error', conn.execute("""
            SELECT a.id FROM analytics.od_route_assignments a
            LEFT JOIN analytics.route_graph_snapshots s
              ON (s.network_release_id,s.graph_version)=(a.network_release_id,a.graph_version)
            WHERE s.sealed IS DISTINCT FROM true ORDER BY a.id
        """).fetchall())
    has_version = conn.execute("SELECT to_regclass('public.alembic_version') AS relation").fetchone()
    versions = (conn.execute('SELECT version_num FROM public.alembic_version ORDER BY version_num').fetchall()
                if has_version['relation'] else [])
    record('missing_alembic_version', 'error', [] if versions else ['public.alembic_version'])
    return {
        'audit_version': 'w8-1',
        'scope': 'schema inventory, FK index coverage, W7 guards and selected data invariants',
        'alembic_versions': [v['version_num'] for v in versions],
        'ok': not any(f['severity'] == 'error' for f in findings),
        'findings': findings,
        'inventory': {'tables': sorted(names), 'constraints': constraints, 'triggers': triggers},
    }


def audit_database(url):
    with psycopg.connect(url.replace('postgresql+psycopg://', 'postgresql://', 1),
                         row_factory=dict_row, connect_timeout=5) as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        conn.execute("SET LOCAL statement_timeout = '30s'")
        return inspect_connection(conn)


def main():
    url = os.environ.get('DATABASE_URL')
    if not url:
        print('DATABASE_URL is required', file=sys.stderr)
        return 2
    try:
        report = audit_database(url)
    except psycopg.Error as error:
        print(f'Database audit failed: {type(error).__name__}; SQLSTATE={error.sqlstate or "unknown"}',
              file=sys.stderr)
        return 2
    result = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(result, encoding='utf-8')
    else:
        print(result, end='')
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
