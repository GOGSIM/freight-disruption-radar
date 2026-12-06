"""Container-side quickstart operations; no Python or SDKs needed on the host."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path


def request(origin: str, path: str, body: dict | None = None):
    req = urllib.request.Request(
        origin.rstrip('/') + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        if response.status != 200:
            raise RuntimeError(f'{path}: expected HTTP200, got {response.status}')
        content = response.read()
        return content.decode() if path == '/' else json.loads(content)


def require(condition: bool, message: str):
    if not condition:
        raise RuntimeError(message)


def check(origin: str, *, full: bool = False) -> dict:
    """Use nginx -> actual API/DB/native. A running static server is insufficient."""
    require('id="u-app"' in request(origin, '/'), 'Unified frontend is missing')
    require(request(origin, '/app-config.json').get('apiUrl') == '/api/v1',
            'Quickstart frontend must use its own /api/v1 proxy')
    ready = request(origin, '/health/ready')
    require(ready.get('ok') is True, 'Backend dependencies are not ready')
    request(origin, '/api/v1/demo-state')
    route = request(origin, '/api/v1/routes/compare', {
        'data_pack': 'dev-mini', 'origin_node_id': '1', 'destination_node_id': '6',
    })
    require(route.get('graph_version') == 'dev-mini-v1', 'Wrong Demo graph identity')
    shortest = route.get('shortest', {})
    require(shortest.get('status') == 'ok' and shortest.get('edge_ids') == ['101', '103', '105']
            and shortest.get('distance_m') == 3000, 'Native Demo route differs from pinned control')
    result = {'status': 'ok', 'mode': 'full' if full else 'basic', 'demo_route_m': 3000}
    if full:
        eu = request(origin, '/api/v1/international')
        require(eu.get('data_pack') == 'eu-nl-de-be-2024' and eu.get('total_tonnage') == 44000,
                'Pinned EU analytics are unavailable or differ')
        require(eu.get('monetary_value') is None and eu.get('risk_available') is False,
                'EU NULL/ML boundary changed')
        require(eu.get('layers', {}).get('zones', {}).get('total') == 2
                and eu.get('layers', {}).get('hazards', {}).get('total') == 3,
                'EU boundary or hazard import is incomplete')
        result['eu_tonnage'] = 44000
    return result


def import_eu():
    from scripts.load_week15_eu import load
    from scripts.week15_sources import RAW_DIR, acquire

    archive = Path('/transfer/w15-eu-sources.zip')
    if archive.exists() and not archive.is_file():
        raise RuntimeError('/transfer/w15-eu-sources.zip must be a ZIP file')
    try:
        source = acquire(archive_path=archive if archive.is_file() else None)
    except Exception as exc:
        raise RuntimeError(
            'EU source acquisition failed. Supply GITHUB_TOKEN with Contents read access, '
            'or put the pinned w15-eu-sources.zip in data/processed/quickstart/. '
            'Check archive size/SHA-256; unverified inputs are never imported. '
            'For a core-only start use radar.cmd basic / sh radar.sh basic.'
        ) from exc
    require(load(RAW_DIR) == 0, 'EU loader did not complete successfully')
    print(json.dumps({'status': 'ok', 'sources': source}))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['check', 'import-eu'])
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.action == 'import-eu':
            import_eu()
        else:
            print(json.dumps(check(os.getenv('QUICKSTART_ORIGIN', 'http://frontend'), full=args.full)))
    except Exception as exc:
        print(f'Quickstart: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
