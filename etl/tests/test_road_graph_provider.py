from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from etl.providers.road_graph import RoadGraphProvider, load_road_graph_snapshot

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml"
OSM_MANIFEST = ROOT / "data" / "sample" / "osm-houston-downtown" / "manifest.yaml"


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

    def test_real_osm_snapshot_preserves_provenance_and_edge_geometry(self) -> None:
        provider = RoadGraphProvider(OSM_MANIFEST)
        result = provider.run()

        self.assertTrue(result.validation.ok, result.validation.issues)
        snapshot = provider.snapshot
        self.assertIsNotNone(snapshot)
        assert snapshot is not None
        self.assertEqual(snapshot.data_pack_id, "osm-houston-downtown")
        self.assertEqual(snapshot.network_release_id, 2026101201)
        self.assertEqual(snapshot.node_count, 350)
        self.assertEqual(snapshot.edge_count, 529)
        self.assertTrue(all(edge.osm_way_id is not None for edge in snapshot.edges))
        self.assertTrue(all(edge.geometry is not None for edge in snapshot.edges))

        extract = OSM_MANIFEST.with_name("osm-extract.json").read_bytes()
        source = provider.manifest.sources[0]
        expected_sha = source.sha256
        self.assertEqual(hashlib.sha256(extract).hexdigest(), expected_sha)
        self.assertEqual(len(extract), source.file_size)


if __name__ == "__main__":
    unittest.main()
