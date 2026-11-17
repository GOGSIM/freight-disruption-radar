import ast
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from backend.app import db


def test_readiness_revision_matches_the_only_migration_head():
    revisions, parents = set(), set()
    root = Path(__file__).resolve().parents[2]
    for path in (root / 'migrations/versions').glob('*.py'):
        for node in ast.parse(path.read_text()).body:
            if not isinstance(node, ast.Assign):
                continue
            names = {target.id for target in node.targets if isinstance(target, ast.Name)}
            if names & {'revision', 'down_revision'}:
                value = ast.literal_eval(node.value)
                if 'revision' in names:
                    revisions.add(value)
                elif value is not None:
                    parents.update(value if isinstance(value, tuple) else (value,))
    assert revisions - parents == {db.EXPECTED_ALEMBIC_VERSION}


@pytest.mark.parametrize('revision,missing,road,expected', [
    ('202611160001', None, True, True),
    ('202611100001', None, True, False),
    ('202611160001', 'ml.models', True, False),
    ('202611160001', None, False, False),
])
def test_readiness_keeps_schema_and_seed_guards(revision, missing, road, expected):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.side_effect = [
        {'version_num': revision},
        *({'relation': None if table == missing else table} for table in db.FOUNDATION_TABLES),
        {'exists': 1} if road else None,
        {'version': 'POSTGIS test'},
    ]
    with patch.object(db, 'is_configured', return_value=True), patch.object(db, 'connect') as connect:
        connect.return_value.__enter__.return_value = connection
        result = db.ready_status()
    assert result['ok'] is expected
    assert result['alembic_version'] == revision
    assert result['missing_tables'] == ([missing] if missing else [])
