from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from etl.manifest import DataPackManifest
from etl.providers.road_graph import (
    INT64_MAX,
    RoadEdgeRecord,
    RoadGraphProvider,
    RoadNodeRecord,
    load_road_graph_snapshot,
)


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml"


class RoadGraphProviderTests(unittest.TestCase):
    def test_dev_mini_graph_snapshot_matches_contract_arrays(self) -> None:
        snapshot = load_road_graph_snapshot(MANIFEST)

        self.assertEqual(snapshot.data_pack_id, "dev-mini")
        self.assertEqual(snapshot.graph_version, "dev-mini-v1")
        self.assertEqual(snapshot.network_release_id, 1)
        self.assertEqual(snapshot.node_count, 6)
        self.assertEqual(snapshot.edge_count, 12)
        self.assertEqual(snapshot.node_ids, [1, 2, 3, 4, 5, 6])
        self.assertEqual(snapshot.edge_ids[:3], [101, 102, 103])
        self.assertEqual(snapshot.edge_from[:3], [1, 2, 2])
        self.assertEqual(snapshot.edge_to[:3], [2, 1, 3])

        payload = snapshot.as_graph_snapshot_payload()
        self.assertEqual(payload["network_release_id"], 1)
        self.assertEqual(payload["edge_distance"][0], 1000.0)
        self.assertEqual(payload["edge_base_risk"][2], 0.81)

    def test_missing_edge_endpoint_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.yaml"
            nodes = root / "road_nodes.csv"
            edges = root / "road_edges.csv"
            manifest.write_text(MANIFEST.read_text(encoding="utf-8"), encoding="utf-8")
            nodes.write_text("node_id,lat,lon\n1,29.75,-95.4\n", encoding="utf-8")
            edges.write_text(
                "edge_id,from_node,to_node,distance_m,fixture_risk\n101,1,99,1000,0.1\n",
                encoding="utf-8",
            )

            provider = RoadGraphProvider(manifest)
            result = provider.run()

            self.assertFalse(result.validation.ok)
            self.assertEqual(result.validation.issues[0].code, "ROAD_EDGE_MISSING_TO_NODE")

    def test_snapshot_records_reject_values_pybind_cannot_represent(self) -> None:
        with self.assertRaises(ValidationError):
            RoadNodeRecord(node_id=INT64_MAX + 1, lat=0.0, lon=0.0)
        with self.assertRaises(ValidationError):
            RoadEdgeRecord(
                edge_id=1,
                from_node=1,
                to_node=2,
                distance_m=float("inf"),
                fixture_risk=0.0,
            )

        with self.assertRaises(ValidationError):
            DataPackManifest.model_validate(
                {
                    "name": "invalid-release",
                    "version": INT64_MAX + 1,
                    "type": "synthetic",
                    "spatial_scope": "test",
                    "temporal_scope": "test",
                    "sources": [],
                }
            )


if __name__ == "__main__":
    unittest.main()
