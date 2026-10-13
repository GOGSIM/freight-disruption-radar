"""Commands for building, auditing, training, and comparing risk models."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ml.features.builder import build_dataset
from ml.features.io import load_observations, read_jsonl, write_observations
from ml.features.leakage import audit_leakage
from ml.training.pipeline import (
    save_artifact,
    sha256_file,
    train_and_compare,
    train_baseline,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ml", description="Freight risk ML pipeline")
    commands = parser.add_subparsers(dest="command", required=True)

    build = commands.add_parser("build-features", help="Build target-labelled feature JSONL")
    build.add_argument("--input", required=True, help="Normalized source JSONL")
    build.add_argument("--output", required=True, help="Feature dataset JSONL")

    audit = commands.add_parser("audit-leakage", help="Audit feature cutoffs and allowlist")
    audit.add_argument("--dataset", required=True)
    audit.add_argument("--report")

    train = commands.add_parser("train", help="Train the Week 6 logistic baseline")
    train.add_argument("--dataset", required=True)
    train.add_argument("--artifact-dir", required=True)
    train.add_argument("--report")

    compare = commands.add_parser("compare", help="Compare Week 7 model candidates")
    compare.add_argument("--dataset", required=True)
    compare.add_argument("--artifact-dir", required=True)
    compare.add_argument("--report")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "build-features":
        observations = build_dataset(read_jsonl(args.input))
        write_observations(args.output, observations)
        print(f"feature build ok: rows={len(observations)} output={args.output}")
        return 0

    observations = load_observations(args.dataset)
    if args.command == "audit-leakage":
        report = audit_leakage(observations).as_dict()
        _write_report(args.report, report)
        print(json.dumps(report, sort_keys=True))
        return 0 if report["ok"] else 1

    dataset_sha256 = sha256_file(args.dataset)
    result = (
        train_baseline(observations, dataset_sha256=dataset_sha256)
        if args.command == "train"
        else train_and_compare(observations, dataset_sha256=dataset_sha256)
    )
    report = result.report()
    save_artifact(
        result.winner,
        args.artifact_dir,
        dataset_sha256=dataset_sha256,
        report=report,
    )
    _write_report(args.report, report)
    print(
        f"model training ok: winner={result.winner.model_name} "
        f"version={result.winner.model_version}"
    )
    return 0


def _write_report(path: str | None, payload: dict[str, object]) -> None:
    if path is None:
        return
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
