import json
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

pytest.importorskip('psycopg')

from scripts import export_db_docs


@pytest.mark.parametrize('legacy_encoding', [None, 'cp1251'])
def test_documentation_cli_checks_and_writes_utf8(tmp_path, monkeypatch, legacy_encoding):
    root = Path(__file__).resolve().parents[2]
    names = [
        'database/docs/week-15-schema.json',
        'database/docs/week-15-data-dictionary.md',
        'docs/er/er-week-15.mmd',
        'docs/er/week-15.md',
    ]
    expected = {}
    for name in names:
        text = (root / name).read_text(encoding='utf-8')
        expected[name] = text.encode('utf-8')
        destination = tmp_path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(text.replace('\n', '\r\n').encode('utf-8'))
    snapshot = json.loads(expected[names[0]])
    monkeypatch.setattr(export_db_docs, 'ROOT', tmp_path)
    monkeypatch.setattr(export_db_docs.psycopg, 'connect', lambda *a, **kw: nullcontext(None))
    monkeypatch.setattr(export_db_docs, 'catalog', lambda connection: snapshot)
    monkeypatch.setenv('DATABASE_URL', 'unused-test-connection')
    if legacy_encoding:
        original_open = Path.open

        def legacy_open(self, mode='r', buffering=-1, encoding=None, errors=None, newline=None):
            if 'b' not in mode and encoding is None:
                encoding = legacy_encoding
            return original_open(self, mode, buffering, encoding, errors, newline)

        monkeypatch.setattr(Path, 'open', legacy_open)
    monkeypatch.setattr(sys, 'argv', ['export_db_docs.py', '--check'])
    export_db_docs.main()
    monkeypatch.setattr(sys, 'argv', ['export_db_docs.py'])
    export_db_docs.main()
    for name in names:
        assert (tmp_path / name).read_bytes() == expected[name]
    monkeypatch.setattr(sys, 'argv', ['export_db_docs.py', '--check'])
    export_db_docs.main()
    (tmp_path / names[1]).write_bytes(b'changed')
    with pytest.raises(SystemExit, match='Schema documentation differs'):
        export_db_docs.main()
