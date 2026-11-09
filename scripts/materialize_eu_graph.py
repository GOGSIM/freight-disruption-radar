"""Unpack the pinned, normalized EU release without contacting upstream services."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tarfile
import tempfile
from pathlib import Path

RELEASE = Path(__file__).resolve().parents[1] / "data/packs/eu-nl-de-be-2024/routing"
FILES = {
    "manifest.yaml",
    "road_nodes.csv",
    "road_edges.csv",
    "restrictions.json",
    "turn-states.json",
    "graph-files.json",
}


def materialize(output: Path, release: Path = RELEASE):
    metadata = json.loads((release / "release.json").read_text(encoding="utf-8"))
    archive = release / "graph.tar.gz"
    if hashlib.sha256(archive.read_bytes()).hexdigest() != metadata["archive_sha256"]:
        raise ValueError("EU release archive checksum mismatch")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="eu-graph-", dir=output.parent) as folder:
        temporary = Path(folder)
        with tarfile.open(archive, "r:gz") as bundle:
            members = bundle.getmembers()
            if (
                len(members) != len(FILES)
                or {m.name for m in members} != FILES
                or any(not m.isfile() or m.size > 50_000_000 for m in members)
            ):
                raise ValueError("Invalid EU archive members")
            for member in members:
                with bundle.extractfile(member) as stream:
                    (temporary / member.name).write_bytes(stream.read())
        checks = json.loads((temporary / "graph-files.json").read_text(encoding="utf-8"))
        if checks["graph_version"] != metadata["graph_version"]:
            raise ValueError("EU release identity mismatch")
        for name, digest in checks["sha256"].items():
            if (
                name not in FILES
                or hashlib.sha256((temporary / name).read_bytes()).hexdigest() != digest
            ):
                raise ValueError("EU graph file checksum mismatch")
        if output.exists():
            if {p.name for p in output.iterdir()} != FILES or any(
                (output / name).read_bytes() != (temporary / name).read_bytes() for name in FILES
            ):
                raise ValueError("Output contains another or modified release; use a new directory")
        else:
            # Rename the fully verified directory on the same filesystem.
            staging = temporary / "verified"
            staging.mkdir()
            for name in FILES:
                (temporary / name).rename(staging / name)
            os.replace(staging, output)
    return output / "manifest.yaml"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(materialize(parser.parse_args().output))
