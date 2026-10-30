from __future__ import annotations

import hashlib
import json
from pathlib import Path

from etl.providers.eurostat import EurostatProvider
from etl.providers.freight import FreightJsonStore

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "data" / "sample" / "eurostat-cross-trade-v0"


def test_pinned_cross_trade_extract_is_reproducible(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    first = EurostatProvider(
        PACK / "manifest.yaml", PACK / "observations.json", FreightJsonStore(state)
    )
    first_result = first.run()
    second = EurostatProvider(
        PACK / "manifest.yaml", PACK / "observations.json", FreightJsonStore(state)
    )
    second_result = second.run()

    assert first_result.validation.ok
    assert first_result.load.inserted_count == 1
    assert second_result.load.skipped_count == 1
    assert first.record_provenance()["id"] == second.record_provenance()["id"]
    assert first.rejection_reasons == {
        "flagged_observation": 1,
        "aggregate_or_unsupported_code": 1,
    }
    row = first.normalized_records[0]
    assert (row.origin_zone_code, row.destination_zone_code, row.commodity_code) == (
        "NL",
        "DE",
        "GT01",
    )
    assert row.tonnage == 1500
    assert (row.monetary_value, row.currency_code, row.price_basis) == (None, None, None)
    assert (row.period_start.isoformat(), row.period_end.isoformat()) == (
        "2024-01-01",
        "2025-01-01",
    )
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert len(saved["freight_flows"]) == len(saved["ingestion_runs"]) == 1


def test_changed_bytes_are_rejected_before_staging(tmp_path: Path) -> None:
    payload = (PACK / "observations.json").read_text(encoding="utf-8").replace("1.5", "1.6")
    changed = tmp_path / "observations.json"
    changed.write_text(payload, encoding="utf-8")
    state = tmp_path / "state.json"
    provider = EurostatProvider(PACK / "manifest.yaml", changed, FreightJsonStore(state))

    result = provider.run()

    assert not result.validation.ok
    assert any(issue.code == "FREIGHT_INPUT_HASH_MISMATCH" for issue in result.validation.issues)
    assert not state.exists()


def test_new_pinned_extract_gets_a_distinct_release(tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    original = EurostatProvider(
        PACK / "manifest.yaml", PACK / "observations.json", FreightJsonStore(state)
    )
    original.run()
    changed = tmp_path / "observations.json"
    changed.write_bytes((PACK / "observations.json").read_bytes().replace(b"1.5", b"1.6"))
    manifest = tmp_path / "manifest.yaml"
    manifest.write_text(
        (PACK / "manifest.yaml")
        .read_text(encoding="utf-8")
        .replace(
            original.record_provenance()["input_sha256"],
            hashlib.sha256(changed.read_bytes()).hexdigest(),
        ),
        encoding="utf-8",
    )
    updated = EurostatProvider(manifest, changed, FreightJsonStore(state))
    result = updated.run()

    assert result.validation.ok
    assert result.load.inserted_count == 1
    assert updated.ingestion_run.release_key != original.ingestion_run.release_key
    saved = json.loads(state.read_text(encoding="utf-8"))
    assert len(saved["freight_flows"]) == len(saved["ingestion_runs"]) == 2


def test_missing_cell_and_wrong_unit_are_explicit(tmp_path: Path) -> None:
    provider = EurostatProvider(PACK / "manifest.yaml", PACK / "observations.json")
    raw = provider.extract()
    del raw["value"]["0"]
    normalized = provider.normalize(raw)
    assert normalized == []
    assert provider.rejection_reasons["missing_observation"] == 1

    provider.manifest.selection["unit"] = ["T"]
    result = provider.validate(provider.extract())
    assert not result.ok
    assert any(issue.code == "EUROSTAT_UNIT" for issue in result.issues)


def test_only_detailed_nst_codes_are_loaded() -> None:
    provider = EurostatProvider(PACK / "manifest.yaml", PACK / "observations.json")
    raw = provider.extract()
    del raw["dimension"]["nst07"]["category"]["index"]["GT02"]
    raw["dimension"]["nst07"]["category"]["index"]["GT20"] = 1
    provider.manifest.selection["nst07"] = ["GT01", "GT20", "TOTAL"]
    raw["status"] = {}

    assert provider.validate(raw).ok
    rows = provider.normalize(raw)
    assert [row.commodity_code for row in rows] == ["GT01", "GT20"]
    assert sum(row.tonnage for row in rows) == 4250
    assert provider.rejection_reasons == {"aggregate_or_unsupported_code": 1}


def test_total_and_transport_components_cannot_be_selected_together() -> None:
    provider = EurostatProvider(PACK / "manifest.yaml", PACK / "observations.json")
    raw = provider.extract()
    raw["size"][2] = 3
    raw["dimension"]["tra_type"]["category"]["index"] = {
        "TOTAL": 0,
        "OWN": 1,
        "HIRE": 2,
    }
    raw["value"] = {"0": 10, "3": 4, "6": 6}
    raw["status"] = {}
    provider.manifest.selection["nst07"] = ["GT01"]
    provider.manifest.selection["tra_type"] = ["TOTAL", "OWN", "HIRE"]

    result = provider.validate(raw)
    assert not result.ok
    assert any(
        issue.code == "EUROSTAT_OVERLAPPING_TRA_TYPE" for issue in result.issues
    )

    provider.manifest.selection["tra_type"] = ["OWN", "HIRE"]
    assert provider.validate(raw).ok
    rows = provider.normalize(raw)
    assert len(rows) == 2
    assert sum(row.tonnage for row in rows) == 10000
