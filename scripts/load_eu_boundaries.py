import argparse
import hashlib
import json
from pathlib import Path

from etl.manifest import DataPackManifest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "contracts/data-packs/eu-nl-de-be-2024/boundaries.json"


def read_boundaries(path, manifest):
    raw = Path(path).read_bytes()
    source = manifest.sources[0]
    if hashlib.sha256(raw).hexdigest() != source.sha256 or len(raw) != source.file_size:
        raise ValueError("Boundary input differs from pinned GISCO source")
    payload = json.loads(raw)
    if payload.get("type") != "FeatureCollection":
        raise ValueError("Expected GISCO FeatureCollection")
    zones = {}
    for feature in payload["features"]:
        code = feature["properties"].get("CNTR_ID")
        if code not in ("NL", "DE"):
            continue
        if code in zones or feature["geometry"]["type"] != "MultiPolygon":
            raise ValueError("Ambiguous or invalid country polygon")
        zones[code] = feature
    if set(zones) != {"NL", "DE"}:
        raise ValueError("Both NL and DE polygons are required")
    return zones


def load_boundaries(database_url, path, manifest=None):
    import psycopg

    manifest = manifest or DataPackManifest.model_validate_json(MANIFEST.read_text())
    zones = read_boundaries(path, manifest)
    source = manifest.sources[0]
    with psycopg.connect(database_url.replace("postgresql+psycopg://", "postgresql://", 1)) as conn:
        source_id = conn.execute(
            """INSERT INTO meta.data_sources(code,name) VALUES ('gisco','Eurostat GISCO') ON
            CONFLICT(code) DO UPDATE SET name=EXCLUDED.name RETURNING id"""
        ).fetchone()[0]
        row = conn.execute(
            """SELECT id,sha256,file_size,source_url FROM meta.dataset_releases WHERE
            source_id=%s AND provenance_kind='external' AND upstream_version=%s FOR UPDATE""",
            (source_id, source.upstream_version),
        ).fetchone()
        if row:
            if row[1:] != (source.sha256, source.file_size, source.url):
                raise ValueError("GISCO release changed; use a new version")
            release_id = row[0]
        else:
            release_id = conn.execute(
                """INSERT INTO
                meta.dataset_releases(source_id,provenance_kind,upstream_version,retrieved_at,source_url,sha256,file_size,spatial_scope,temporal_scope,schema_version)
                VALUES (%s,'external',%s,%s,%s,%s,%s,%s,%s,'gisco-country-v1') RETURNING id""",
                (
                    source_id,
                    source.upstream_version,
                    source.retrieved_at,
                    source.url,
                    source.sha256,
                    source.file_size,
                    manifest.spatial_scope,
                    manifest.temporal_scope,
                ),
            ).fetchone()[0]
        for code, feature in sorted(zones.items()):
            geom = json.dumps(feature["geometry"])
            name = feature["properties"]["NAME_ENGL"]
            row = conn.execute(
                """SELECT name,ST_AsEWKB(geom)=ST_AsEWKB(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326))
                FROM core.freight_zones WHERE source_release_id=%s AND source_record_id=%s FOR
                UPDATE""",
                (geom, release_id, code),
            ).fetchone()
            if row:
                if row != (name, True):
                    raise ValueError("Published zone changed; use a new boundary release")
            else:
                conn.execute(
                    """INSERT INTO
                    core.freight_zones(source_release_id,source_record_id,name,geom) VALUES
                    (%s,%s,%s,ST_SetSRID(ST_GeomFromGeoJSON(%s),4326))""",
                    (release_id, code, name, geom),
                )
    return release_id


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--database-url", required=True)
    args = parser.parse_args()
    print(f"zone_release_id={load_boundaries(args.database_url, args.input)}")


if __name__ == "__main__":
    main()
