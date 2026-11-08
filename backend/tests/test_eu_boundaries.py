import hashlib
import json
import os
from contextlib import contextmanager
from uuid import uuid4

import pytest

from etl.manifest import load_manifest
from scripts.load_eu_boundaries import MANIFEST, load_boundaries, read_boundaries


def boundary_input(tmp_path):
    manifest = load_manifest(MANIFEST)
    manifest.sources[0].upstream_version = "test-" + uuid4().hex
    points = [[4.123456789123, 50], [5, 50], [5, 51], [4.123456789123, 50]]
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"CNTR_ID": code, "NAME_ENGL": code},
                "geometry": {"type": "MultiPolygon", "coordinates": [[points]]},
            }
            for code in ("NL", "DE")
        ],
    }
    path = tmp_path / "boundaries.json"
    path.write_text(json.dumps(payload))
    raw = path.read_bytes()
    manifest.sources[0].sha256 = hashlib.sha256(raw).hexdigest()
    manifest.sources[0].file_size = len(raw)
    return manifest, path


def test_boundaries_reject_changed_source_bytes(tmp_path):
    manifest, path = boundary_input(tmp_path)
    assert set(read_boundaries(path, manifest)) == {"NL", "DE"}
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="pinned"):
        read_boundaries(path, manifest)


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="Requires disposable PostgreSQL")
def test_boundary_repeat_precision_and_atomic_failure(tmp_path, monkeypatch):
    import psycopg

    manifest, path = boundary_input(tmp_path)
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url) as conn:
        conn.execute("SELECT 1")

        @contextmanager
        def shared(*args, **kwargs):
            with conn.transaction():
                yield conn

        monkeypatch.setattr(psycopg, "connect", shared)
        release_id = load_boundaries(url, path, manifest)
        assert load_boundaries(url, path, manifest) == release_id
        conn.execute(
            "DELETE FROM core.freight_zones WHERE source_release_id=%s AND source_record_id='DE'",
            (release_id,),
        )
        conn.execute(
            "UPDATE core.freight_zones SET name='changed' "
            "WHERE source_release_id=%s AND source_record_id='NL'",
            (release_id,),
        )
        with pytest.raises(ValueError, match="Published zone changed"):
            load_boundaries(url, path, manifest)
        rows = conn.execute(
            "SELECT source_record_id FROM core.freight_zones WHERE source_release_id=%s",
            (release_id,),
        ).fetchall()
        assert rows == [("NL",)]
        conn.rollback()
