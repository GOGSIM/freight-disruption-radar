"""Launcher failure boundaries plus actual loopback HTTP smoke-check tests."""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from scripts.quickstart import check

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def origin():
    state = {'ready': True, 'edges': ['101', '103', '105'], 'eu': True, 'api': '/api/v1'}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            payload = {
                '/app-config.json': {'apiUrl': state['api']},
                '/health/ready': {'ok': state['ready']},
                '/api/v1/demo-state': {},
                '/api/v1/international': {
                    'data_pack': 'eu-nl-de-be-2024', 'total_tonnage': 44000,
                    'monetary_value': None, 'risk_available': False,
                    'layers': {'zones': {'total': 2}, 'hazards': {'total': 3}},
                },
            }
            if self.path == '/api/v1/international' and not state['eu']:
                self.send_response(409); self.end_headers(); return
            data = b'<main id="u-app"></main>' if self.path == '/' else json.dumps(payload[self.path]).encode()
            self.send_response(200); self.end_headers(); self.wfile.write(data)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            assert body['origin_node_id'] == '1' and body['destination_node_id'] == '6'
            self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps({'graph_version': 'dev-mini-v1', 'shortest': {
                'status': 'ok', 'edge_ids': state['edges'], 'distance_m': 3000,
            }}).encode())

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
    yield f'http://127.0.0.1:{server.server_port}', state
    server.shutdown(); server.server_close(); thread.join()


def test_full_check_uses_real_http_and_requires_complete_eu(origin):
    url, state = origin
    assert check(url, full=True)['eu_tonnage'] == 44000
    state['eu'] = False
    assert check(url)['status'] == 'ok'
    with pytest.raises(Exception, match='409'):
        check(url, full=True)


@pytest.mark.parametrize('bad', ['ready', 'edges', 'api'])
def test_static_page_or_wrong_native_result_never_claims_success(origin, bad):
    url, state = origin
    state[bad] = {'ready': False, 'edges': ['111'], 'api': 'http://localhost:9999/api/v1'}[bad]
    with pytest.raises(RuntimeError):
        check(url)


@pytest.mark.parametrize('action,failure', [('start', 'prepare-eu'), ('basic', 'info'), ('bogus', '')])
def test_launcher_propagates_failures_and_never_deletes_volumes(tmp_path, action, failure):
    fake = tmp_path / 'fake tools'; fake.mkdir()
    log = tmp_path / 'calls.jsonl'
    worker = fake / 'docker_stub.py'
    worker.write_text(
        "import json,os,sys\n"
        "a=sys.argv[1:]\n"
        "with open(os.environ['TEST_DOCKER_LOG'],'a') as f:f.write(json.dumps(a)+'\\n')\n"
        "if 'port' in a:print('127.0.0.1:19090')\n"
        "raise SystemExit(7 if os.environ['TEST_DOCKER_FAIL'] in a and os.environ['TEST_DOCKER_FAIL'] else 0)\n"
    )
    if os.name == 'nt':
        (fake / 'docker.cmd').write_text(f'@"{sys.executable}" "{worker}" %*\n')
        command = ['cmd', '/c', str(ROOT / 'radar.cmd'), action]
    else:
        stub = fake / 'docker'
        stub.write_text(f'#!{sys.executable}\nexec(compile(open({str(worker)!r}).read(),{str(worker)!r},"exec"))\n')
        stub.chmod(0o755)
        command = ['sh', str(ROOT / 'radar.sh'), action]
    env = {**os.environ, 'PATH': str(fake) + os.pathsep + os.environ['PATH'],
           'TEST_DOCKER_LOG': str(log), 'TEST_DOCKER_FAIL': failure, 'FDR_PROJECT': 'quickstart-test'}
    result = subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, timeout=30)
    assert result.returncode != 0
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    assert not any('-v' in call or '--volumes' in call for call in calls)
    if action == 'start':
        assert any('prepare-eu' in call for call in calls)
        assert not any('check' in call for call in calls)
    if action == 'bogus':
        assert not calls
