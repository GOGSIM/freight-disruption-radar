"""Download the exact Week 10 upstream files, refusing changed source bytes."""

from __future__ import annotations

import argparse
import hashlib
import urllib.request
from pathlib import Path

from etl.manifest import load_manifest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "packs" / "eu-nl-de-be-2024"
OUTPUT = ROOT / "data" / "raw" / "week-10-eu"
SOURCES = {
    "eurostat": (PACK / "manifest.yaml", OUTPUT / "eurostat-road-go-cta-gtt-2024-gt01-gt04.json"),
    "gdacs": (PACK / "gdacs-manifest.yaml", OUTPUT / "gdacs-floods-2024-jul09-jul24.json"),
}


def fetch(name: str) -> Path:
    manifest_path, destination = SOURCES[name]
    source = load_manifest(manifest_path).sources[0]
    if destination.exists():
        content = destination.read_bytes()
    else:
        with urllib.request.urlopen(source.url, timeout=60) as response:
            content = response.read()
    digest = hashlib.sha256(content).hexdigest()
    if digest != source.sha256 or len(content) != source.file_size:
        raise ValueError(
            f"{name}: upstream bytes differ from pinned manifest; retain the original raw file "
            "or create a new reviewed release manifest"
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        destination.write_bytes(content)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=[*SOURCES, "all"])
    args = parser.parse_args()
    for name in SOURCES if args.source == "all" else [args.source]:
        print(f"{name}: {fetch(name)}")


if __name__ == "__main__":
    main()
