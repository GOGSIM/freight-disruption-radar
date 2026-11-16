from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import os
import re
import statistics
from datetime import UTC, datetime
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'database/benchmarks/week-13'
SIGNATURE = 'analytics.affected_roads(bigint,bigint,text,text,double precision)'
MODES = ('auto', 'force_custom_plan', 'force_generic_plan')
CASES = {
    'single_selective': "(1,1,'w13-0','dwithin',100)",
    'multiple_selective': "(2,1,'w13-0','dwithin',100)",
    'multiple_broad': "(2,1,'w13-0','dwithin',100000)",
    'multiple_intersects': "(2,1,'w13-0','intersects',0)",
}


def internal_query(definition):
    match = re.search(r'RETURN QUERY\s+(SELECT[\s\S]*?);\s*END;', definition, re.I)
    if match is None:
        raise ValueError('Cannot locate the installed affected_roads RETURN QUERY')
    original = match.group(1)
    query = original.replace('core.road_edges', 'pg_temp.w13_roads')
    query = query.replace('core.hazard_geometries', 'pg_temp.w13_hazards')
    for index, name in enumerate(('p_hazard_id', 'p_network_release_id',
                                  'p_graph_version', 'p_method', 'p_buffer_m'), 1):
        query = re.sub(r'\b' + name + r'\b', f'${index}', query)
    return original, query


def measure(connection, arguments, repeats):
    execute = 'EXECUTE w13_affected' + arguments
    rows = connection.execute(execute).fetchall()
    if not rows or len({row[0] for row in rows}) != len(rows):
        raise ValueError('Fixture must return nonempty, unique directed edges')
    digest = hashlib.sha256(json.dumps(rows, default=str).encode()).hexdigest()
    for _ in range(6):
        connection.execute(execute).fetchall()
    plans = [connection.execute('EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ' + execute)
             .fetchone()[0][0] for _ in range(repeats)]
    times = sorted(plan['Execution Time'] for plan in plans)
    counts = connection.execute(
        "SELECT generic_plans,custom_plans FROM pg_prepared_statements "
        "WHERE name='w13_affected'"
    ).fetchone()
    return {'rows': len(rows), 'sha256': digest, 'median_ms': statistics.median(times),
            'p95_ms': times[math.ceil(len(times) * .95) - 1], 'plans': plans,
            'generic_plans': counts[0], 'custom_plans': counts[1]}


def run(connection, repeats):
    definition = connection.execute('SELECT pg_get_functiondef(%s::regprocedure)',
                                    (SIGNATURE,)).fetchone()[0]
    original, query = internal_query(definition)
    connection.execute("SET LOCAL statement_timeout='120s'")
    setup = (INPUT / 'setup.sql').read_text().split('CREATE TEMP TABLE w13_freight')[0]
    connection.execute(setup.replace('generate_series(1,100000)', 'generate_series(1,10000)'))
    connection.execute((INPUT / 'affected-roads-setup.sql').read_text())
    connection.execute('ANALYZE w13_roads')
    connection.execute('ANALYZE w13_hazards')
    report = {'created_at': datetime.now(UTC).isoformat(), 'repeats': repeats,
              'server': connection.execute('SELECT version(),postgis_full_version()').fetchone(),
              'migration': connection.execute('SELECT version_num FROM alembic_version').fetchone()[0],
              'function_definition': definition,
              'function_sha256': hashlib.sha256(definition.encode()).hexdigest(),
              'original_statement': original, 'measured_statement': query,
              'fixture': '10000 roads, 5 graph versions; single and 3 overlapping hazard geometries',
              'scope': 'Complete installed RETURN QUERY, table names rebound to temporary clones; '
                       'parameters unchanged, prepared plan cache exercised; no function guard cost',
              'warmup': '7 executions per case before measured executions; one session',
              'cases': CASES, 'before': {}, 'after': {}}
    for phase in ('before', 'after'):
        if phase == 'after':
            connection.execute((INPUT / 'candidate.sql').read_text()
                               .replace('core.road_edges', 'pg_temp.w13_roads'))
            connection.execute('ANALYZE w13_roads')
        for mode in MODES:
            connection.execute('SET LOCAL plan_cache_mode=' + mode)
            connection.execute('PREPARE w13_affected(bigint,bigint,text,text,double precision) AS '
                               + query)
            report[phase][mode] = {}
            for name, arguments in CASES.items():
                report[phase][mode][name] = measure(connection, arguments, repeats)
                print(f'{phase}/{mode}/{name} complete', flush=True)
            connection.execute('DEALLOCATE w13_affected')
    reference = report['before']['auto']
    for phase in ('before', 'after'):
        for mode in MODES:
            for name, result in report[phase][mode].items():
                if (result['rows'], result['sha256']) != (reference[name]['rows'],
                                                        reference[name]['sha256']):
                    raise ValueError(f'Result mismatch: {phase}/{mode}/{name}')
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--repeats', type=int, default=20)
    args = parser.parse_args()
    if args.repeats < 2:
        parser.error('At least two repetitions are required')
    with psycopg.connect(os.environ['DATABASE_URL']) as connection:
        try:
            report = run(connection, args.repeats)
        finally:
            connection.rollback()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(report, indent=2) + '\n').encode()
    if args.output.suffix == '.gz':
        args.output.write_bytes(gzip.compress(encoded, mtime=0))
    else:
        args.output.write_bytes(encoded)
    for mode in MODES:
        for name in CASES:
            before = report['before'][mode][name]['median_ms']
            after = report['after'][mode][name]['median_ms']
            print(f'{mode}/{name}: {before:.3f} -> {after:.3f} ms')


if __name__ == '__main__':
    main()
