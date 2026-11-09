"""Optional, explicitly configured EU graph. No network or ETL inside requests."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from etl.manifest import load_manifest

PACK_ID = "eu-nl-de-be-2024"


def configured_manifest() -> Path | None:
    value = os.getenv("ROUTING_EU_GRAPH_MANIFEST")
    if not value:
        return None
    path = Path(value).resolve()
    checks = json.loads(path.with_name("graph-files.json").read_text(encoding="utf-8"))
    expected_files = {"manifest.yaml", "road_nodes.csv", "road_edges.csv"}
    allowed_files = expected_files | {"restrictions.json", "turn-states.json"}
    if (
        path.name != "manifest.yaml"
        or not expected_files <= set(checks["sha256"])
        or not set(checks["sha256"]) <= allowed_files
    ):
        raise ValueError("Invalid EU graph checksum index")
    for name, expected in checks["sha256"].items():
        actual = hashlib.sha256(path.with_name(name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"EU graph checksum mismatch: {name}")
    manifest = load_manifest(path)
    if (
        manifest.name != PACK_ID
        or manifest.type != "real"
        or manifest.graph_version != checks["graph_version"]
        or checks["policy_version"] != "osm-motor-vehicle-major-roads-v2"
        or (manifest.turn_state_file and manifest.turn_state_file not in checks["sha256"])
    ):
        raise ValueError("EU graph identity/policy mismatch")
    return path
