"""Load the pinned EU demo sources into the already migrated Compose database."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from etl.cli import main as etl_main
from scripts.load_eu_boundaries import load_boundaries
from scripts.week15_sources import FILES, PACK, checked_bytes


def load(input_dir: Path) -> int:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required")
    for name in FILES:
        checked_bytes(name, (input_dir / name).read_bytes())
    eurostat = input_dir / "eurostat-road-go-cta-gtt-2024-gt01-gt04.json"
    gdacs = input_dir / "gdacs-floods-2024-jul09-jul24.json"
    eurostat_args = [
        "ingest", "eurostat", "--manifest", str(PACK / "manifest.yaml"),
        "--input", str(eurostat), "--database-url", database_url,
    ]
    if etl_main([*eurostat_args, "--prepare-only"]) != 0:
        raise RuntimeError("Eurostat release preparation failed")
    zone_release_id = load_boundaries(database_url, input_dir / "countries-2024.geojson")
    if etl_main([*eurostat_args, "--zone-release-id", str(zone_release_id)]) != 0:
        raise RuntimeError("Eurostat load failed")
    if etl_main([
        "ingest", "gdacs-geojson", "--manifest", str(PACK / "gdacs-manifest.yaml"),
        "--input", str(gdacs), "--database-url", database_url,
    ]) != 0:
        raise RuntimeError("GDACS load failed")
    print(json.dumps({"status": "ok", "zone_release_id": str(zone_release_id)}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("/tmp/w15-eu"))
    args = parser.parse_args()
    return load(args.input_dir)


if __name__ == "__main__":
    raise SystemExit(main())
