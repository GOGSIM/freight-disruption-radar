"""Bootstrap CLI entrypoint for future ETL providers."""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="etl", description="Freight ETL bootstrap CLI")
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("doctor", help="Run ETL bootstrap checks")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "doctor":
        print("etl bootstrap ok")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

