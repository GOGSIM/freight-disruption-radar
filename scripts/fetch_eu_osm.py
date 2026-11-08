"""Fetch only the pinned OSM response; changed upstream bytes require a new release."""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

from scripts.materialize_eu_graph import RELEASE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads((RELEASE / "source.json").read_text(encoding="utf-8"))
    if args.output.exists():
        raw = args.output.read_bytes()
    else:
        request = urllib.request.Request(
            source["url"], headers={"User-Agent": "FreightRadar-POC/1.0"}
        )
        with urllib.request.urlopen(request, timeout=240) as response:
            raw = response.read(source["file_size"] + 1)
    if len(raw) != source["file_size"] or hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError(
            "Upstream bytes changed; use the normalized release or a reviewed new source release"
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    print(args.output)


if __name__ == "__main__":
    main()
