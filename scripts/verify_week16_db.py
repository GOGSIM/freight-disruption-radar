from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'database/audits/week-16/freeze.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text_hash(path):
    return hashlib.sha256(path.read_text(encoding='utf-8').encode('utf-8')).hexdigest()


def verify_files(root=ROOT):
    frozen = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    actual = {p.relative_to(root).as_posix() for p in (root / 'migrations/versions').glob('*.py')}
    expected = {name for name in frozen['files'] if name.startswith('migrations/versions/')}
    require(actual == expected, 'Frozen migration inventory changed')
    for name, digest in frozen['files'].items():
        require((root / name).is_file() and text_hash(root / name) == digest,
                f'Frozen file differs: {name}')
    return frozen


def get(api, path):
    with urllib.request.urlopen(api.rstrip('/') + path, timeout=45) as response:
        return json.load(response)


def query(connection, name, params=None):
    source = (ROOT / 'database/queries/week16' / name).read_text(encoding='utf-8')
    return connection.execute(source, params).fetchall()


def verify_demo(connection, api):
    contexts = query(connection, 'context.sql')
    require(len(contexts) == 1, 'Expected one bootstrapped dev-mini context')
    context = contexts[0]
    params = {key: str(context[key]) for key in (
        'run_id', 'freight_release_id', 'assignment_version', 'period_start', 'period_end')}
    mvp = get(api, '/api/v1/mvp?' + urllib.parse.urlencode(params))
    require(mvp['context']['graph_version'] == context['graph_version'], 'MVP graph mismatch')
    require(mvp['context']['network_release_id'] == str(context['network_release_id']),
            'MVP network release mismatch')
    require(all(mvp['context'][key] == 'synthetic' for key in (
        'hazard_provenance', 'freight_provenance', 'network_provenance')), 'MVP provenance mismatch')
    spatial = query(connection, 'affected.sql', context)
    require(spatial, 'Demo must contain affected roads')
    actual = mvp['layers']['affected']
    require(not actual['truncated'] and actual['total'] == len(spatial), 'Affected layer count mismatch')
    expected_geometry = {row['edge_id']: row['geometry'] for row in spatial}
    features = actual['features']
    require(len(features) == len(expected_geometry), 'Duplicated or missing affected edge')
    require({f['properties']['edge_id']: f['geometry'] for f in features} == expected_geometry,
            'Actual affected_roads differs from saved map geometry')
    exposure = query(connection, 'exposure.sql', context)
    require(sorted(mvp['exposure']['commodities'], key=lambda r: r['commodity_id']) ==
            sorted(exposure, key=lambda r: r['commodity_id']), 'Exposure SQL/API mismatch')
    total = sum(r['total_tonnage'] for r in exposure)
    independent = connection.execute(
        "SELECT sum(tonnage)::double precision AS total FROM core.freight_flows f "
        "JOIN core.transport_modes m ON m.id=f.transport_mode_id AND m.code='road' "
        'WHERE source_release_id=%s AND period_start=%s AND period_end=%s',
        (context['freight_release_id'], context['period_start'], context['period_end']),
    ).fetchone()['total']
    require(total == independent and total > 0, 'Freight total must match source flows')
    eu = get(api, '/api/v1/international')
    freight_id = int(eu['release_ids']['freight'])
    eu_rows = query(connection, 'eu-freight.sql', {'freight_release_id': freight_id})
    require({r['code']: r['tonnage'] for r in eu_rows} == {'agriculture': 31000, 'food': 13000},
            'Pinned Eurostat totals changed')
    require(sum(r['tonnage'] for r in eu_rows) == eu['total_tonnage'] == 44000,
            'EU SQL/API total mismatch')
    require(all(r['valued_flows'] == 0 for r in eu_rows) and eu['monetary_value'] is None
            and eu['currency_code'] is None and eu['risk_available'] is False, 'EU NULL/risk mismatch')
    for key, table, where, id_field in [
        ('zones', 'core.freight_zones', 'source_release_id', 'boundaries'),
        ('hazards', 'core.hazard_geometries', 'source_release_id', 'hazards'),
    ]:
        rows = connection.execute(
            f'SELECT ST_AsGeoJSON(geom,15)::json AS geometry FROM {table} WHERE {where}=%s',
            (int(eu['release_ids'][id_field]),),
        ).fetchall()
        layer = eu['layers'][key]
        canonical = lambda values: sorted(json.dumps(v, sort_keys=True) for v in values)
        require(not layer['truncated'] and layer['total'] == len(rows) == (2 if key == 'zones' else 3),
                f'EU {key} count mismatch')
        require(canonical(r['geometry'] for r in rows) ==
                canonical(f['geometry'] for f in layer['features']), f'EU {key} geometry mismatch')
    return {'mvp': {'query': params, 'tonnage': total,
                    'exposed': sum(r['exposed_tonnage'] for r in exposure),
                    'affected_edges': len(spatial)},
            'eu': {'tonnage': eu['total_tonnage'], 'zones': 2, 'hazards': 3,
                   'release_ids': eu['release_ids']}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--files-only', action='store_true')
    parser.add_argument('--api-url')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    require(not (args.files_only and args.api_url), '--api-url requires live DB verification')
    if args.output:
        args.output.unlink(missing_ok=True)
    frozen = verify_files()
    result = {'status': 'ok', 'checked_at': datetime.now(UTC).isoformat(),
              'scope': 'meta/core/analytics/ml; not app, roles, ACL or infrastructure',
              'freeze_sha256': text_hash(ROOT / MANIFEST), 'revision': frozen['revision'],
              'files_checked': len(frozen['files']), 'database_checked': False}
    if not args.files_only:
        import psycopg
        from psycopg.rows import dict_row
        from scripts.export_db_docs import catalog

        with psycopg.connect(os.environ['DATABASE_URL'], row_factory=dict_row) as connection:
            actual = catalog(connection)
            expected = json.loads((ROOT / frozen['catalog']).read_text(encoding='utf-8'))
            require(actual == expected, 'Installed schema differs from frozen catalog')
            require(actual['revisions'] == [frozen['revision']], 'Unexpected Alembic revision')
            connection.execute("SET LOCAL statement_timeout='45s'")
            result['database_checked'] = True
            if args.api_url:
                result.update(verify_demo(connection, args.api_url))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf-8', newline='\n')
    print(json.dumps(result, ensure_ascii=True))


if __name__ == '__main__':
    main()
