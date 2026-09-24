from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from etl.manifest import load_manifest


ROOT = Path(__file__).resolve().parents[2]


class ManifestTests(unittest.TestCase):
    def test_dev_mini_manifest_loads(self) -> None:
        manifest = load_manifest(ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml")

        self.assertEqual(manifest.name, "dev-mini")
        self.assertEqual(manifest.version, 1)
        self.assertEqual(manifest.sources[0].id, "synthetic")
        self.assertIsNone(manifest.sources[0].url)
        self.assertIsNone(manifest.sources[0].sha256)

    def test_invalid_manifest_fails_validation(self) -> None:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".yaml", delete=False) as file:
            file.write(
                "\n".join(
                    [
                        "name: ''",
                        "version: 0",
                        "type: synthetic",
                        "spatial_scope: bootstrap-only",
                        "temporal_scope: bootstrap-only",
                        "sources:",
                        "  - id: synthetic",
                        "    upstream_version: local-v1",
                    ]
                )
            )
            path = Path(file.name)

        try:
            with self.assertRaises(ValidationError):
                load_manifest(path)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()

