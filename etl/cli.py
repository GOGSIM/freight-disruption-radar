"""Bootstrap CLI entrypoint for future ETL providers."""

from __future__ import annotations

import argparse

from etl.manifest import load_manifest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="etl", description="Freight ETL bootstrap CLI")
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("doctor", help="Run ETL bootstrap checks")
    validate_manifest = subparsers.add_parser("validate-manifest", help="Validate a data-pack manifest")
    validate_manifest.add_argument("path", help="Path to a manifest YAML file")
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
