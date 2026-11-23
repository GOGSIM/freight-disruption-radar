"""Regression checks for the evidence tool; stdlib only, no public services."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import verify


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((verify.HERE / "address-inputs.json").read_text(encoding="utf-8"))

    def test_invalid_input_cannot_silently_change_evidence(self):
        bad = copy.deepcopy(self.catalog)
        bad["points"].append(bad["points"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate point"):
            verify.validate_catalog(bad)
        for value in (float("nan"), float("inf"), True, 91):
            with self.subTest(value=value):
                bad = copy.deepcopy(self.catalog)
                bad["points"][0]["lat"] = value
                with self.assertRaisesRegex(ValueError, "Invalid coordinate"):
                    verify.validate_catalog(bad)

    def test_cross_pack_pair_is_rejected(self):
        bad = copy.deepcopy(self.catalog)
        bad["pairs"][0]["destination"] = "eu-museum"
        with self.assertRaisesRegex(ValueError, "Cross-pack"):
            verify.validate_catalog(bad)

    def test_zero_length_is_not_a_primary_route(self):
        same = {"physical_node_id": "6905285054"}
        with self.assertRaisesRegex(ValueError, "same endpoint"):
            verify.require_pair_kind({"id": "hou-2", "purpose": "nonzero_route"}, same, same)
        self.assertTrue(verify.require_pair_kind(
            {"id": "hou-zero", "purpose": "zero_length_regression"}, same, same))

    def test_saved_evidence_tampering_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            path.write_text('{"network_release_id": null}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Saved evidence differs"):
                verify.compare_evidence(path, {"network_release_id": "1"})

    def test_optimized_python_still_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "verify.py").write_text(
                (verify.HERE / "verify.py").read_text(encoding="utf-8"), encoding="utf-8")
            (root / "source.txt").write_text("altered snapshot", encoding="utf-8")
            (root / "source-blobs.json").write_text(
                json.dumps({"source.txt": "0" * 40}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-O", str(root / "verify.py"), "--repo", str(root),
                 "--output", str(root / "result.json")],
                capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Baseline mismatch: source.txt", result.stderr)
            self.assertFalse((root / "result.json").exists())


if __name__ == "__main__":
    unittest.main()
