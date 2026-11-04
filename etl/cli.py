"""Bootstrap CLI entrypoint for future ETL providers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from etl.manifest import load_manifest
from etl.providers.eurostat import EurostatProvider
from etl.providers.faf import FafJsonStore, FafProvider, build_eda_summary, build_freight_summary
from etl.providers.freight import FreightJsonStore
from etl.providers.gdacs_geojson import GdacsGeoJsonProvider
from etl.providers.hazards import HazardProvider, build_hazard_list
from etl.providers.postgres_freight import MissingFreightMapping, PostgresFreightStore
from etl.providers.postgres_gdacs import PostgresGdacsStore
from etl.providers.road_graph import RoadGraphProvider


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="etl", description="Freight ETL bootstrap CLI")
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("doctor", help="Run ETL bootstrap checks")
    validate_manifest = subparsers.add_parser(
        "validate-manifest",
        help="Validate a data-pack manifest",
    )
    validate_manifest.add_argument("path", help="Path to a manifest YAML file")

    ingest = subparsers.add_parser("ingest", help="Run an ETL provider")
    ingest_subparsers = ingest.add_subparsers(dest="provider")
    faf = ingest_subparsers.add_parser("faf", help="Ingest FAF freight-flow CSV data")
    faf.add_argument("--manifest", required=True, help="Path to the data-pack manifest YAML")
    faf.add_argument("--flows", help="Path to freight_flows.csv; defaults beside the manifest")
    faf.add_argument(
        "--state-path",
        default="data/processed/faf-state.json",
        help="Idempotent local staging store path",
    )
    faf.add_argument("--summary-json", help="Optional path for a freight summary JSON export")
    faf.add_argument("--eda-json", help="Optional path for a compact EDA JSON export")
    faf.add_argument("--report-json", help="Optional provenance and rejection report JSON")
    eurostat = ingest_subparsers.add_parser(
        "eurostat", help="Normalize a pinned local road_go_cta_gtt JSON-stat extract"
    )
    eurostat.add_argument("--manifest", required=True, help="Versioned data-pack manifest")
    eurostat.add_argument("--input", required=True, help="Local JSON-stat 2.0 file")
    eurostat.add_argument("--state-path", default="data/processed/eurostat-state.json")
    eurostat.add_argument("--report-json", default="data/processed/eurostat-report.json")
    eurostat.add_argument("--database-url", help="Load a pinned real extract into PostgreSQL")
    eurostat.add_argument(
        "--zone-release-id", type=int, help="Reviewed boundary release containing NL/DE zones"
    )
    eurostat.add_argument(
        "--prepare-only",
        action="store_true",
        help="Create release and NST mappings before zone setup",
    )
    gdacs_geojson = ingest_subparsers.add_parser(
        "gdacs-geojson", help="Ingest a pinned GDACS Events API FeatureCollection"
    )
    gdacs_geojson.add_argument("--manifest", required=True)
    gdacs_geojson.add_argument("--input", required=True)
    gdacs_geojson.add_argument("--database-url")
    gdacs_geojson.add_argument("--report-json", default="data/processed/gdacs-report.json")
    road_graph = ingest_subparsers.add_parser(
        "road-graph",
        help="Validate and normalize a road graph snapshot",
    )
    road_graph.add_argument("--manifest", required=True, help="Path to the data-pack manifest YAML")
    road_graph.add_argument("--nodes", help="Path to road_nodes.csv; defaults beside the manifest")
    road_graph.add_argument("--edges", help="Path to road_edges.csv; defaults beside the manifest")
    road_graph.add_argument("--snapshot-json", help="Optional path for a GraphSnapshot JSON export")
    road_graph.add_argument(
        "--database-url",
        help=(
            "Optional PostgreSQL URL; when set, replace this snapshot in core.road_nodes/road_edges"
        ),
    )
    hazards = ingest_subparsers.add_parser(
        "hazards",
        help="Normalize NOAA/FEMA/GDACS hazard feeds",
    )
    hazards.add_argument("--manifest", required=True, help="Path to the data-pack manifest YAML")
    hazards.add_argument("--noaa", help="Path to NOAA hazards CSV; defaults beside the manifest")
    hazards.add_argument("--fema", help="Path to FEMA disasters CSV; defaults beside the manifest")
    hazards.add_argument("--gdacs", help="Path to GDACS alerts JSON; defaults beside the manifest")
    hazards.add_argument("--hazards-json", help="Optional path for API hazard-list JSON export")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "doctor":
        print("etl bootstrap ok")
        return 0
    if args.command == "validate-manifest":
        manifest = load_manifest(args.path)
        print(f"manifest ok: {manifest.name} v{manifest.version}")
        return 0
    if args.command == "ingest" and args.provider == "faf":
        provider = FafProvider(
            manifest_path=args.manifest,
            flows_path=args.flows,
            store=FafJsonStore(args.state_path),
        )
        result = provider.run()
        if not result.validation.ok:
            for issue in result.validation.issues:
                print(f"{issue.severity}: {issue.code}: {issue.message}")
            return 1

        summary = build_freight_summary(provider.normalized_records)
        eda = build_eda_summary(provider.normalized_records)
        _write_json(args.summary_json, summary)
        _write_json(args.eda_json, eda)
        _write_json(args.report_json, provider.record_provenance())
        print(
            "faf ingest ok: "
            f"inserted={result.load.inserted_count} "
            f"updated={result.load.updated_count} "
            f"skipped={result.load.skipped_count} "
            f"total_tonnage={summary['total_tonnage']}"
        )
        return 0
    if args.command == "ingest" and args.provider == "eurostat":
        manifest = load_manifest(args.manifest)
        if args.prepare_only and not args.database_url:
            print("error: --prepare-only requires --database-url")
            return 1
        store = (
            PostgresFreightStore(args.database_url, manifest, args.zone_release_id)
            if args.database_url
            else FreightJsonStore(args.state_path)
        )
        provider = EurostatProvider(args.manifest, args.input, store=store)
        if args.prepare_only:
            raw = provider.extract()
            validation = provider.validate(raw)
            if not validation.ok:
                for issue in validation.issues:
                    print(f"{issue.severity}: {issue.code}: {issue.message}")
                return 1
            print(f"eurostat release prepared: release_id={store.prepare_release()}")
            return 0
        try:
            result = provider.run()
        except MissingFreightMapping as exc:
            _write_json(
                args.report_json,
                {
                    "provider": "eurostat",
                    "status": "failed_mapping",
                    "input_sha256": provider.input_sha256,
                    "error": str(exc),
                },
            )
            print(f"error: EUROSTAT_MAPPING: {exc}")
            return 1
        if not result.validation.ok:
            for issue in result.validation.issues:
                print(f"{issue.severity}: {issue.code}: {issue.message}")
            _write_json(
                args.report_json,
                {
                    "provider": "eurostat",
                    "status": "failed_validation",
                    "input_sha256": provider.input_sha256,
                    "issues": [issue.model_dump() for issue in result.validation.issues],
                },
            )
            return 1
        report = provider.record_provenance()
        if args.database_url:
            report["database_release_id"] = store.release_id
            report["zone_release_id"] = store.zone_release_id
        _write_json(args.report_json, report)
        print(
            "eurostat ingest ok: "
            f"inserted={result.load.inserted_count} "
            f"updated={result.load.updated_count} "
            f"skipped={result.load.skipped_count} "
            f"rejected={provider.rejected_count}"
        )
        return 0
    if args.command == "ingest" and args.provider == "gdacs-geojson":
        store = PostgresGdacsStore(args.database_url) if args.database_url else None
        provider = GdacsGeoJsonProvider(args.manifest, args.input, store=store)
        result = provider.run()
        if not result.validation.ok:
            for issue in result.validation.issues:
                print(f"{issue.severity}: {issue.code}: {issue.message}")
            _write_json(
                args.report_json,
                {
                    **provider.record_provenance(),
                    "status": "failed_validation",
                    "issues": [issue.model_dump() for issue in result.validation.issues],
                },
            )
            return 1
        _write_json(args.report_json, provider.record_provenance())
        print(
            "gdacs ingest ok: "
            f"inserted={result.load.inserted_count} "
            f"skipped={result.load.skipped_count} "
            f"outside_scope={provider.rejection_reasons.get('outside_selected_countries', 0)}"
        )
        return 0
    if args.command == "ingest" and args.provider == "road-graph":
        provider = RoadGraphProvider(
            manifest_path=args.manifest,
            nodes_path=args.nodes,
            edges_path=args.edges,
            database_url=args.database_url,
        )
        result = provider.run()
        if not result.validation.ok:
            for issue in result.validation.issues:
                print(f"{issue.severity}: {issue.code}: {issue.message}")
            return 1
        if provider.snapshot is None:
            print("error: ROAD_GRAPH_EMPTY_SNAPSHOT: provider did not produce a snapshot")
            return 1

        _write_json(args.snapshot_json, provider.snapshot.as_graph_snapshot_payload())
        print(
            "road graph ingest ok: "
            f"nodes={provider.snapshot.node_count} "
            f"edges={provider.snapshot.edge_count} "
            f"graph_version={provider.snapshot.graph_version}"
        )
        return 0
    if args.command == "ingest" and args.provider == "hazards":
        provider = HazardProvider(
            manifest_path=args.manifest,
            noaa_path=args.noaa,
            fema_path=args.fema,
            gdacs_path=args.gdacs,
        )
        result = provider.run()
        if not result.validation.ok:
            for issue in result.validation.issues:
                print(f"{issue.severity}: {issue.code}: {issue.message}")
            return 1

        _write_json(args.hazards_json, build_hazard_list(provider.normalized_records))
        sources = sorted({record.source for record in provider.normalized_records})
        types = sorted({record.type for record in provider.normalized_records})
        print(
            "hazards ingest ok: "
            f"records={result.normalized_count} "
            f"sources={','.join(sources)} "
            f"types={','.join(types)}"
        )
        return 0
    return 0


def _write_json(path: str | None, payload: Any) -> None:
    if path is None:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
