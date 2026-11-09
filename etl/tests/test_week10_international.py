from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

from etl.data_packs import catalog_rows
from etl.providers.eurostat import EurostatProvider
from etl.providers.gdacs_geojson import GdacsGeoJsonProvider
from etl.providers.postgres_freight import NST_CANONICAL

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "data" / "packs" / "eu-nl-de-be-2024"
TEACHING = ROOT / "data" / "sample" / "eurostat-cross-trade-v0" / "observations.json"


def test_real_pack_rejects_unpinned_teaching_input() -> None:
    provider = EurostatProvider(PACK / "manifest.yaml", TEACHING)
    result = provider.run()
    assert not result.validation.ok
    assert any(issue.code == "FREIGHT_INPUT_HASH_MISMATCH" for issue in result.validation.issues)


def test_nst_mapping_uses_semantic_internal_codes() -> None:
    assert NST_CANONICAL["GT01"][0] == "agriculture"
    assert NST_CANONICAL["GT04"][0] == "food"
    assert not any(code == source.lower() for source, (code, _) in NST_CANONICAL.items())


def test_real_eu_pack_is_planned_without_graph() -> None:
    class EmptyRegistry:
        def entry_for(self, _: str) -> None:
            raise KeyError

    rows = {row["id"]: row for row in catalog_rows(EmptyRegistry())}
    assert rows["eu-nl-de-be-2024"]["status"] == "planned"
    assert rows["eu-nl-de-be-2024"]["graph_version"] is None


def _gdacs_fixture(tmp_path: Path, *, geometry: dict | None = None) -> tuple[Path, Path]:
    feature = {
        "type": "Feature",
        "geometry": geometry or {"type": "Point", "coordinates": [5.4046, 51.4191]},
        "properties": {
            "eventtype": "FL",
            "eventid": 1102757,
            "episodeid": 2,
            "alertlevel": "Green",
            "fromdate": "2024-07-12T01:00:00",
            "todate": "2024-07-22T01:00:00",
            "affectedcountries": [{"iso2": "NL"}],
        },
    }
    other = json.loads(json.dumps(feature))
    other["properties"]["eventid"] = 999
    other["properties"]["affectedcountries"] = [{"iso2": "PH"}]
    payload = json.dumps({"type": "FeatureCollection", "features": [feature, other]}).encode()
    data_path = tmp_path / "gdacs.json"
    data_path.write_bytes(payload)
    manifest = yaml.safe_load((PACK / "gdacs-manifest.yaml").read_text(encoding="utf-8"))
    manifest["sources"][0]["sha256"] = hashlib.sha256(payload).hexdigest()
    manifest["sources"][0]["file_size"] = len(payload)
    manifest_path = tmp_path / "manifest.yaml"
    manifest_path.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    return manifest_path, data_path


def test_gdacs_normalizes_pinned_centroid_and_filters_countries(tmp_path: Path) -> None:
    manifest, data = _gdacs_fixture(tmp_path)
    provider = GdacsGeoJsonProvider(manifest, data)
    result = provider.run()
    assert result.validation.ok
    assert result.normalized_count == 1
    assert provider.rejection_reasons == {"outside_selected_countries": 1}
    row = provider.normalized_records[0]
    assert row.source_event_id == "FL:1102757:2"
    assert row.start_at.isoformat() == "2024-07-12T01:00:00+00:00"
    assert row.geometry_method == "source-geojson"
    assert provider.record_provenance()["geometry_semantics"].endswith("not hazard footprint")


def test_gdacs_rejects_changed_bytes_and_bad_geometry(tmp_path: Path) -> None:
    manifest, data = _gdacs_fixture(tmp_path)
    data.write_bytes(data.read_bytes() + b" ")
    result = GdacsGeoJsonProvider(manifest, data).run()
    assert any(issue.code == "GDACS_INPUT_MISMATCH" for issue in result.validation.issues)
    manifest, data = _gdacs_fixture(tmp_path, geometry={"type": "Point", "coordinates": [500, 51]})
    result = GdacsGeoJsonProvider(manifest, data).run()
    assert any(issue.code == "GDACS_FEATURE" for issue in result.validation.issues)
