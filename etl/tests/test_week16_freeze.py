import json
import shutil

import pytest

from scripts import verify_week16_db as check


@pytest.fixture
def frozen(tmp_path):
    manifest = check.verify_files()
    for name in [check.MANIFEST, *manifest['files']]:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(check.ROOT / name, target)
    return tmp_path


@pytest.mark.parametrize('checkout_newline', [b'\n', b'\r\n'])
def test_checkout_line_endings_do_not_change_freeze(frozen, checkout_newline):
    manifest = check.verify_files(frozen)
    for name in manifest['files']:
        path = frozen / name
        # Simulate either Unix or Windows checkout before preparing the fixture.
        source = path.read_text(encoding='utf-8').encode('utf-8')
        path.write_bytes(source.replace(b'\n', checkout_newline))
        normalized = path.read_text(encoding='utf-8').encode('utf-8')
        path.write_bytes(normalized.replace(b'\n', b'\r\n'))
    assert check.verify_files(frozen) == manifest


@pytest.mark.parametrize('change', ['edit', 'remove', 'add'])
def test_migration_drift_is_rejected(frozen, change):
    path = next((frozen / 'migrations/versions').glob('*.py'))
    if change == 'edit':
        path.write_text('different migration\n', encoding='utf-8')
    elif change == 'remove':
        path.unlink()
    else:
        (path.parent / 'new_revision.py').write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match='Frozen'):
        check.verify_files(frozen)


def test_catalog_drift_is_rejected(frozen):
    manifest = check.verify_files(frozen)
    path = frozen / manifest['catalog']
    catalog = json.loads(path.read_text(encoding='utf-8'))
    catalog['revisions'] = ['unexpected']
    path.write_text(json.dumps(catalog), encoding='utf-8')
    with pytest.raises(ValueError, match='Frozen file differs'):
        check.verify_files(frozen)


def test_demo_requires_unambiguous_context(monkeypatch):
    monkeypatch.setattr(check, 'query', lambda *args: [])
    with pytest.raises(ValueError, match='one bootstrapped'):
        check.verify_demo(None, 'http://unused')
