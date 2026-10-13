"""Local W6 teaching panel; reads saved impacts, never modifies the database."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PSQL = '/Applications/Postgres.app/Contents/Versions/18/bin/psql'
SQL = """
SELECT COALESCE(json_agg(row_to_json(result)), '[]'::json) FROM (
 SELECT h.source_record_id AS event, i.impact_version, i.method, i.buffer_m,
        count(*) AS affected_edges, sum(e.length_m) AS length_m,
        max(i.computed_at) AS computed_at,
        json_agg(json_build_object('road',e.source_record_id,'length_m',e.length_m)
                 ORDER BY e.source_record_id) AS roads
 FROM analytics.hazard_road_impacts i
 JOIN core.hazard_events h ON h.id=i.hazard_id
 JOIN core.road_edges e ON e.id=i.edge_id
 JOIN meta.dataset_releases r ON r.id=e.network_release_id AND r.id=h.source_release_id
 JOIN meta.data_sources s ON s.id=r.source_id
 WHERE s.code='w6-learning-demo' AND r.provenance_kind='synthetic'
   AND r.upstream_version='v1' AND r.synthetic_key='w6-learning-demo-v1'
   AND e.graph_version='w6-learning-v1' AND h.source_record_id='demo-flood-1'
   AND i.impact_version IN ('w6-learning-intersects-v1','w6-learning-dwithin-1200-v1')
 GROUP BY h.id,h.source_record_id,i.impact_version,i.method,i.buffer_m
 ORDER BY i.buffer_m
) result;
"""


class Handler(BaseHTTPRequestHandler):
    def send(self, status, content, kind):
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path in ('/', '/impacts.html'):
            self.send(200, (ROOT / 'frontend/src/features/impacts/impacts.html').read_bytes(),
                      'text/html; charset=utf-8')
        elif self.path == '/api/impacts':
            try:
                run = subprocess.run(
                    [PSQL, '-X', '-w', '-h', 'localhost', '-p', '5433', '-U', 'viet',
                     '-d', 'freight_w6', '-A', '-t', '-v', 'ON_ERROR_STOP=1',
                     '-c', 'BEGIN READ ONLY; SET LOCAL statement_timeout=5000; ' + SQL + ' COMMIT;'],
                    capture_output=True, text=True, timeout=10, check=True)
                # Quiet mode is not needed: JSON is the sole array line among command tags.
                payload = next(line for line in run.stdout.splitlines() if line.startswith('['))
                json.loads(payload)
                self.send(200, payload.encode(), 'application/json; charset=utf-8')
            except (OSError, subprocess.SubprocessError, ValueError, StopIteration):
                self.send(503, json.dumps({'error': 'Не удалось прочитать freight_w6. Проверьте Postgres.app, порт 5433 и выполнение w6_save_both_methods.sql.'}, ensure_ascii=False).encode(),
                          'application/json; charset=utf-8')
        else:
            self.send(404, b'Not found', 'text/plain')


if __name__ == '__main__':
    server = ThreadingHTTPServer(('127.0.0.1', 8766), Handler)
    print('Панель W6: http://127.0.0.1:8766 — остановка Ctrl+C', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
