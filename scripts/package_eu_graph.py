"""Create a bounded, deterministic normalized release (never raw OSM bytes)."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

from etl.manifest import load_manifest
from scripts.materialize_eu_graph import FILES


def package(folder: Path, output: Path):
    checks = json.loads((folder / "graph-files.json").read_text(encoding="utf-8"))
    checks["sha256"] = {
        name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
        for name in sorted(FILES - {"graph-files.json"})
    }
    (folder / "graph-files.json").write_text(
        json.dumps(checks, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as bundle:
        for name in sorted(FILES):
            data = (folder / name).read_bytes()
            member = tarfile.TarInfo(name)
            member.size = len(data)
            bundle.addfile(member, io.BytesIO(data))
    compressed = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=compressed, mode="wb", mtime=0) as stream:
        stream.write(buffer.getvalue())
    archive = compressed.getvalue()
    if len(archive) > 25_000_000:
        raise ValueError(f"Normalized release exceeds the 25 MB budget: {len(archive)} bytes")
    metadata = {
        "graph_version": checks["graph_version"],
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "archive_size": len(archive),
        "policy_version": checks["policy_version"],
        "source_sha256": load_manifest(folder / "manifest.yaml").sources[0].sha256,
    }
    if output.exists() and (output / "release.json").exists():
        previous = json.loads((output / "release.json").read_text(encoding="utf-8"))
        if (
            previous["graph_version"] == metadata["graph_version"]
            and previous["archive_sha256"] != metadata["archive_sha256"]
        ):
            raise ValueError(
                "A published graph version cannot change; use a new release directory/version"
            )
    output.mkdir(parents=True, exist_ok=True)
    (output / "graph.tar.gz").write_bytes(archive)
    (output / "release.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.graph, args.output)))
