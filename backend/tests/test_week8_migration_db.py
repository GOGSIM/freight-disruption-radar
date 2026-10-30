import importlib
import os
from uuid import uuid4
from unittest.mock import patch

import pytest

psycopg=pytest.importorskip('psycopg')
from backend.app import db

pytestmark=pytest.mark.skipif(not os.environ.get('DATABASE_URL'),reason='Requires disposable migrated DB')
migration=importlib.import_module('migrations.versions.202610230001_week8_integrity')


def test_migration_refuses_duplicate_artifacts_without_deleting_them():
    with db.connect() as conn:
        try:
            with patch.object(migration.op,'execute',side_effect=conn.execute):
                migration.downgrade()
                source=conn.execute("INSERT INTO meta.data_sources(code,name) VALUES (%s,'W8 migration test') RETURNING id",('w8-preflight-'+uuid4().hex,)).fetchone()['id']
                conn.execute('''INSERT INTO meta.dataset_releases(source_id,provenance_kind,upstream_version,
                    retrieved_at,source_url,sha256,file_size,spatial_scope,temporal_scope,schema_version)
                    SELECT %s,'external','v1',now(),'https://example.invalid',repeat('a',64),1,'test','test','v1'
                    FROM generate_series(1,2)''',(source,))
                with pytest.raises(psycopg.errors.RaiseException,match='Duplicate external release artifacts'):
                    with conn.transaction():
                        migration.upgrade()
                assert conn.execute('SELECT count(*) AS n FROM meta.dataset_releases WHERE source_id=%s',(source,)).fetchone()['n']==2
        finally:
            conn.rollback()


def test_synthetic_key_is_unique_across_upstream_versions():
    with db.connect() as conn:
        try:
            source=conn.execute("INSERT INTO meta.data_sources(code,name) VALUES (%s,'W8 synthetic test') RETURNING id",('w8-key-'+uuid4().hex,)).fetchone()['id']
            statement="""INSERT INTO meta.dataset_releases(source_id,provenance_kind,upstream_version,synthetic_key,spatial_scope,temporal_scope,schema_version)
                VALUES (%s,'synthetic',%s,'same-pack','test','test','v1')"""
            conn.execute(statement,(source,'v1'))
            with pytest.raises(psycopg.errors.UniqueViolation):
                with conn.transaction():conn.execute(statement,(source,'v2'))
        finally:
            conn.rollback()
