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
    final = commands.add_parser(
        "week12-final", help="Audit and train on a Houston historical export"
    )
    final.add_argument("--dataset", required=True)
    final.add_argument("--manifest", required=True)
    final.add_argument("--artifact-dir", required=True)
    final.add_argument("--report", required=True)
    final.add_argument("--features-output", required=True,
                       help="Ignored inference export for held-out Houston hazards")
    infer_batch = commands.add_parser(
        "infer-batch", help="Run trusted offline inference for multiple hazard contexts"
    )
    infer_batch.add_argument("--contexts", required=True, help="JSON array of risk contexts")
    infer_batch.add_argument("--output", required=True, help="Ignored batch result JSON")
    errors = commands.add_parser(
        "week13-errors", help="Analyze W12 model errors on Houston validation only"
    )
    errors.add_argument("--dataset", required=True)
    errors.add_argument("--manifest", required=True)
    errors.add_argument("--artifact-dir", required=True)
    errors.add_argument("--report", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "infer-batch":
        from backend.app.risk import build_risk_service
        from ml.inference.identity import batch_fingerprint
        from ml.inference.service import RiskInferenceContext, RiskModelService

        service = build_risk_service()
        if not isinstance(service, RiskModelService):
            raise RuntimeError(service.reason)
        contexts_json = json.loads(Path(args.contexts).read_text(encoding="utf-8"))
        if not isinstance(contexts_json, list):
            raise ValueError("batch contexts must be a JSON array")
        contexts = [RiskInferenceContext.model_validate(item) for item in contexts_json]
        batches = service.predict_many(contexts)
        _write_report(args.output, {
            "format": "risk-inference-batch-v1",
            "batches": [
                {"batch_fingerprint": batch_fingerprint(batch), **batch.model_dump(mode="json")}
                for batch in batches
            ],
        })
        print(f"batch inference ok: hazards={len(batches)} output={args.output}")
        return 0
    if args.command == "build-features":
        observations = build_dataset(read_jsonl(args.input))
        write_observations(args.output, observations)
        print(f"feature build ok: rows={len(observations)} output={args.output}")
        return 0

    observations = load_observations(args.dataset)
    if args.command == "week13-errors":
        from ml.evaluation.week13 import validation_error_report
        from ml.training.pipeline import load_artifact
        from ml.training.week12 import four_way_temporal_split, validate_export

        validate_export(args.dataset, args.manifest, observations)
        bundle, metadata = load_artifact(args.artifact_dir)
        if metadata["dataset_sha256"] != sha256_file(args.dataset):
            raise ValueError("model artifact and Houston dataset do not match")
        validation = four_way_temporal_split(observations).validation
        _write_report(args.report, validation_error_report(bundle, validation))
        print(f"validation error report ready: {args.report}")
        return 0
    if args.command == "week12-final":
        from ml.training.week12 import train_week12, validate_export

        manifest = validate_export(args.dataset, args.manifest, observations)
        result = train_week12(observations, dataset_sha256=sha256_file(args.dataset))
        report = result.report()
        report["export"] = manifest
        _write_heldout_features(args.features_output, result.split.test)
        report["heldout_features_sha256"] = sha256_file(args.features_output)
        save_artifact(result.winner, args.artifact_dir,
                      dataset_sha256=sha256_file(args.dataset), report=report)
        _write_report(args.report, report)
        print(f"week12 model ready: {result.winner.model_version}")
        return 0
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


def _write_heldout_features(path: str, rows: list) -> None:
    from ml.features.schema import RiskFeatureVector

    grouped = {}
    for row in rows:
        features = RiskFeatureVector.model_validate({
            key: getattr(row, key) for key in RiskFeatureVector.model_fields
        })
        grouped.setdefault(row.hazard_id, {}).setdefault(row.impact_version, []).append(
            features.model_dump(mode="json")
        )
    hazards = [
        {"data_pack": "osm-houston-downtown", "hazard_id": hazard_id,
         "calculations": [
             {"graph_version": "osm-houston-downtown-20261012",
              "impact_version": impact_version, "status": "ready", "features": features}
             for impact_version, features in sorted(calculations.items())
         ]}
        for hazard_id, calculations in sorted(grouped.items())
    ]
    _write_report(path, {"export_version": "risk-feature-export-v1", "hazards": hazards})


if __name__ == "__main__":
    raise SystemExit(main())
