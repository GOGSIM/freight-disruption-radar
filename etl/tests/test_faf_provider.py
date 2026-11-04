from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from etl.providers.faf import (
    FafJsonStore,
    FafProvider,
    build_eda_summary,
    build_freight_summary,
    synthetic_release_key,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml"


class FafProviderTests(unittest.TestCase):
    def test_dev_mini_ingest_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "faf-state.json"

            first = FafProvider(MANIFEST, store=FafJsonStore(state_path))
            first_result = first.run()
            second = FafProvider(MANIFEST, store=FafJsonStore(state_path))
            second_result = second.run()

            self.assertTrue(first_result.validation.ok)
            self.assertEqual(first_result.load.inserted_count, 2)
            self.assertEqual(first_result.load.skipped_count, 0)
            self.assertTrue(second_result.validation.ok)
            self.assertEqual(second_result.load.inserted_count, 0)
            self.assertEqual(second_result.load.skipped_count, 2)

            state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(len(state["freight_flows"]), 2)
            self.assertEqual(len(state["ingestion_runs"]), 1)
            self.assertEqual(
                set(state["freight_flows"][0]),
                {
                    "data_pack",
                    "manifest_version",
                    "source_record_id",
                    "origin_zone_id",
                    "destination_zone_id",
                    "commodity_code",
                    "weight_tons",
                    "value_usd",
                },
            )

    def test_dev_mini_summary_matches_api_contract(self) -> None:
        provider = FafProvider(MANIFEST)
        result = provider.run()

        self.assertTrue(result.validation.ok)
        summary = build_freight_summary(provider.normalized_records)
        eda = build_eda_summary(provider.normalized_records)

        self.assertEqual(summary["data_pack"], "dev-mini")
        self.assertEqual(summary["total_tonnage"], 150000.0)
        self.assertEqual(summary["total_value_usd"], 240000000.0)
        self.assertEqual(summary["flow_count"], 2)
        self.assertEqual(summary["top_commodities"][0]["code"], "FOOD")
        self.assertEqual(eda["od_pair_count"], 1)
        self.assertEqual(eda["commodity_count"], 2)

    def test_summary_rejects_mixed_price_bases(self) -> None:
        provider = FafProvider(MANIFEST)
        provider.run()
        records = list(provider.normalized_records)
        records[1] = records[1].model_copy(update={"price_basis": "other-basis"})
        with self.assertRaisesRegex(ValueError, "price bases"):
            build_freight_summary(records)

    def test_synthetic_release_key_is_stable(self) -> None:
        provider = FafProvider(MANIFEST)

        self.assertEqual(
            synthetic_release_key(provider.manifest),
            '["dev-mini","1","synthetic",[["synthetic","local-v1"]]]',
        )

    def test_invalid_faf_rows_stop_before_load(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.yaml"
            flows = root / "freight_flows.csv"
            manifest.write_text(MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
            flows.write_text(
                "\n".join(
                    [
                        "flow_id,origin_zone,destination_zone,commodity_code,weight_tons,value_usd",
                        "1,zone-west,zone-east,FOOD,-1,100",
                    ]
                ),
                encoding="utf-8",
            )

            provider = FafProvider(manifest, store=FafJsonStore(root / "state.json"))
            result = provider.run()

            self.assertFalse(result.validation.ok)
            self.assertEqual(result.load.inserted_count, 0)
            self.assertFalse((root / "state.json").exists())


if __name__ == "__main__":
    unittest.main()
