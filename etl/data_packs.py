"""Manifest-backed catalog shared by API discovery and routing bootstrap."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from etl.manifest import load_manifest

ROOT = Path(__file__).resolve().parents[1]
ROUTABLE_MANIFESTS = {
    "dev-mini": ROOT / "data" / "sample" / "dev-mini" / "manifest.yaml",
    "osm-houston-downtown": ROOT / "data" / "sample" / "osm-houston-downtown" / "manifest.yaml",
}
EUROSTAT_MANIFEST = ROOT / "data" / "sample" / "eurostat-cross-trade-v0" / "manifest.yaml"
EUROSTAT_REAL_MANIFEST = ROOT / "data" / "packs" / "eu-nl-de-be-2024" / "manifest.yaml"
PLANNED_NAMES = {
    "us-gulf": "US Gulf",
    "eurostat-cross-trade-v0": "Eurostat Cross-trade v0",
    "eu-nl-de-be-2024": "NL to DE, Belgian carriers (2024)",
}
READY_NAMES = {
    "dev-mini": "Development Mini Pack",
    "osm-houston-downtown": "OpenStreetMap Houston Downtown",
}


def catalog_rows(
    router_registry: Any, database_rows: list[dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Expose only snapshots verified against their manifest as routable packs."""
    rows = {row["id"]: dict(row) for row in database_rows or []}
    rows.setdefault("eu-nl-de-be-2024", {
        "id": "eu-nl-de-be-2024", "name": "EU NL-DE representative road POC",
        "status": "planned", "graph_version": None,
    })
    manifests = getattr(router_registry, "manifests", ROUTABLE_MANIFESTS)
    for pack_id, manifest_path in manifests.items():
        manifest = load_manifest(manifest_path)
        if manifest.name != pack_id or not manifest.graph_version:
            raise ValueError(f"Invalid routable data-pack manifest: {pack_id}")
        try:
            entry = router_registry.entry_for(pack_id)
        except KeyError:
            entry = None
        except ValueError:
            entry = None
        ready = (
            entry is not None
            and entry.snapshot.data_pack_id == pack_id
            and entry.snapshot.graph_version == manifest.graph_version
            and entry.snapshot.network_release_id
            == (manifest.network_release_id or manifest.version)
        )
        rows[pack_id] = {
            "id": pack_id,
            "name": rows.get(pack_id, {}).get(
                "name", READY_NAMES.get(pack_id, PLANNED_NAMES.get(pack_id, pack_id))
            ),
            "status": "ready" if ready else "planned",
            "graph_version": manifest.graph_version if ready else None,
        }
    declared_rows = {pack_id: rows[pack_id] for pack_id in manifests}
    eurostat = load_manifest(EUROSTAT_MANIFEST)
    if eurostat.name != "eurostat-cross-trade-v0" or eurostat.graph_version is not None:
        raise ValueError("Eurostat v0 must remain a freight-only planned pack")
    real_eurostat = load_manifest(EUROSTAT_REAL_MANIFEST)
    if real_eurostat.name != "eu-nl-de-be-2024" or real_eurostat.type != "real":
        raise ValueError("Invalid real Eurostat pack manifest")
    for pack_id, name in PLANNED_NAMES.items():
        if pack_id in ROUTABLE_MANIFESTS:
            continue
        rows[pack_id] = {
            "id": pack_id,
            "name": rows.get(pack_id, {}).get("name", name),
            "status": "planned",
            "graph_version": None,
        }
    rows.update(declared_rows)
    for pack_id, row in rows.items():
        if pack_id not in manifests and pack_id not in PLANNED_NAMES:
            row["status"] = "planned"
            row["graph_version"] = None
    return sorted(rows.values(), key=lambda row: (row["status"] != "ready", row["id"]))
