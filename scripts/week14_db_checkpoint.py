from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ['meta', 'core', 'analytics', 'ml']


def snapshot(connection, *, profile='fixture'):
    if profile not in ('fixture', 'application'):
        raise ValueError('Unknown checkpoint profile')
    relations = connection.execute(
        "SELECT n.nspname,c.relname,c.relkind FROM pg_class c "
        "JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE (n.nspname=ANY(%s) OR (n.nspname='public' AND c.relname='alembic_version')) "
        "AND c.relkind IN ('r','m','S') ORDER BY 1,2", (SCHEMAS,),
    ).fetchall()
    data = {}
    for schema, name, kind in relations:
        query = sql.SQL('SELECT row_to_json(t)::text FROM {} t').format(
            sql.Identifier(schema, name)
        )
        if kind == 'S':
            query = sql.SQL(
                "SELECT json_build_object('last_value',last_value,'is_called',is_called)::text "
                'FROM {}'
            ).format(sql.Identifier(schema, name))
        rows = sorted(row[0] for row in connection.execute(query))
        data[f'{schema}.{name}'] = {
            'kind': kind, 'rows': len(rows),
            'sha256': hashlib.sha256(json.dumps(rows).encode()).hexdigest(),
        }
    definitions = connection.execute(
        "SELECT 'constraint',n.nspname,c.relname,x.conname,pg_get_constraintdef(x.oid) "
        "FROM pg_constraint x JOIN pg_class c ON c.oid=x.conrelid "
        "JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=ANY(%s) "
        "UNION ALL SELECT 'index',schemaname,tablename,indexname,indexdef "
        "FROM pg_indexes WHERE schemaname=ANY(%s) "
        "UNION ALL SELECT 'trigger',n.nspname,c.relname,t.tgname,pg_get_triggerdef(t.oid) "
        "FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
        "JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE n.nspname=ANY(%s) AND NOT t.tgisinternal "
        "UNION ALL SELECT 'function',n.nspname,'',p.proname,pg_get_functiondef(p.oid) "
        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname=ANY(%s) ORDER BY 1,2,3,4,5", (SCHEMAS,) * 4,
    ).fetchall()
    required = ('core.road_edges', 'core.hazard_geometries', 'core.freight_flows',
                'analytics.scenario_results')
    if profile == 'fixture':
        required += ('analytics.od_route_assignments', 'analytics.od_route_edges',
                     'analytics.hazard_road_impacts', 'analytics.mv_edge_freight_load')
    else:
        required += ('public.alembic_version', 'analytics.scenarios',
                     'ml.prediction_batches', 'ml.risk_predictions')
    for table in required:
        if data.get(table, {}).get('rows', 0) < 1:
            raise ValueError(f'Restore checkpoint must contain {table}')
    if profile == 'application':
        # HTTP/native capture establishes the real result payloads separately.
        # Do not seed or claim the W7 synthetic affected_roads oracle here.
        return {'format': 'w17-application-db-v1', 'relations': data,
                'definitions': [list(row) for row in definitions],
                'scope': 'meta/core/analytics/ml and public.alembic_version; '
                         'not app, owners, ACL, roles or server configuration'}
    affected = connection.execute(
        "SELECT a.* FROM core.hazard_events h CROSS JOIN LATERAL "
        "analytics.affected_roads(h.id,h.source_release_id,'w7-native','intersects',0) a "
        "WHERE h.source_record_id='w7-native' ORDER BY a.edge_id"
    ).fetchall()
    if len(affected) != 2:
        raise ValueError('Restored affected_roads must return both fixture edges')
    return {'format': 'week14-participant1-db-v1', 'relations': data,
            'definitions': [list(row) for row in definitions], 'affected_roads': affected}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['seed', 'capture', 'verify'])
    parser.add_argument('--checkpoint', type=Path)
    parser.add_argument('--profile', choices=['fixture', 'application'], default='fixture',
                        help='application captures real HTTP/native state without SQL fixtures')
    args = parser.parse_args()
    if os.environ.get('WEEK14_DISPOSABLE_DB') != '1':
        parser.error('WEEK14_DISPOSABLE_DB=1 is required')
    if args.action != 'seed' and args.checkpoint is None:
        parser.error('--checkpoint is required')
    if args.action == 'seed' and args.profile != 'fixture':
        parser.error('The application profile cannot seed a database')
    with psycopg.connect(os.environ['WEEK14_DATABASE_URL']) as connection:
        if args.action == 'seed':
            if connection.execute('SELECT count(*) FROM core.road_edges').fetchone()[0]:
                raise ValueError('Seed requires an empty dedicated database')
            connection.execute((ROOT / 'database/tests/od_routes_fixture.sql').read_text())
            connection.execute((ROOT / 'database/tests/week14/restore-fixture.sql').read_text())
        else:
            connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            result = json.loads(json.dumps(snapshot(connection, profile=args.profile), default=str))
            if args.action == 'capture':
                args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
                args.checkpoint.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
            elif result != json.loads(args.checkpoint.read_text(encoding='utf-8')):
                raise ValueError(
                    'Restored rows, sequences, constraints, indexes or functions differ'
                )
    print(f'week14 DB {args.action}: OK')


if __name__ == '__main__':
    main()
