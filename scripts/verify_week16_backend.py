"""Reproduce the pinned synthetic model twice; this is not release approval."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from ml.features.io import load_observations
from ml.features.leakage import audit_leakage
from ml.training.pipeline import load_artifact, sha256_file
from scripts.week15_sources import ROOT, SPEC_PATH, verified_archive

CANONICAL_DATASET_SHA256 = "9f02d6f7bd25c9a62b17c1cfa2e7b63603ca5017314b03d3d341841f7b4ce1ec"
MODEL_IDENTITIES = {
    CANONICAL_DATASET_SHA256: "logistic_regression-risk-features-v1-dcba55ddd2bb",
    "74f67a8f85faa5e0b3642e709b7be7db747bf64419ff1e93e23ccb48713aab72":
        "logistic_regression-risk-features-v1-8a589c370f0b",
}
SOURCE = ROOT / "data/sample/dev-mini/ml/historical-source-v1.jsonl"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def pinned_identity(content: bytes) -> tuple[str, str]:
    canonical = hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()
    digest = hashlib.sha256(content).hexdigest()
    require(canonical == CANONICAL_DATASET_SHA256 and digest in MODEL_IDENTITIES,
            "pinned feature dataset changed")
    return digest, MODEL_IDENTITIES[digest]


def reproduce(target: Path) -> dict:
    dataset = target / "features.jsonl"
    artifact = target / "artifact"
    report = target / "training.json"
    for args in (
        ["build-features", "--input", str(SOURCE), "--output", str(dataset)],
        ["train", "--dataset", str(dataset), "--artifact-dir", str(artifact),
         "--report", str(report)],
    ):
        subprocess.run([sys.executable, "-m", "ml.cli", *args], cwd=ROOT, check=True)
    bundle, metadata = load_artifact(artifact)
    rows = load_observations(dataset)
    audit = audit_leakage(rows)
    require(audit.ok and len(rows) == 15, "synthetic dataset/leakage audit changed")
    digest, model_version = pinned_identity(dataset.read_bytes())
    require(metadata["dataset_sha256"] == digest,
            "pinned feature dataset changed")
    require(bundle.model_version == model_version, "pinned model identity changed")
    training = json.loads(report.read_text(encoding="utf-8"))
    require([training["split"][part]["rows"] for part in ("train", "validation", "test")]
            == [9, 3, 3], "grouped temporal split changed")
    return {
        "dataset_sha256": metadata["dataset_sha256"],
        "canonical_dataset_sha256": CANONICAL_DATASET_SHA256,
        "model_version": bundle.model_version,
        "feature_schema_version": bundle.feature_schema_version,
        "artifact_sha256": metadata["artifact_sha256"],
        "probabilities": bundle.predict_probabilities(rows),
        "audit": audit.as_dict(),
        "training": training,
    }


def compare_runs(first: dict, second: dict) -> None:
    for key in ("dataset_sha256", "model_version", "feature_schema_version", "audit", "training"):
        require(first[key] == second[key], f"independent runs differ: {key}")
    left, right = first["probabilities"], second["probabilities"]
    require(len(left) == len(right) == 15, "incomplete prediction vector")
    require(all(math.isfinite(a) and math.isfinite(b) and 0 <= a <= 1 and 0 <= b <= 1
                and math.isclose(a, b, rel_tol=0, abs_tol=1e-12)
                for a, b in zip(left, right, strict=True)), "prediction reproduction failed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "data/processed/week16-backend.json")
    parser.add_argument("--archive", type=Path, help="Also verify the original W15 source ZIP")
    args = parser.parse_args()
    # Invalidate old success before any operation that can fail.
    args.output.unlink(missing_ok=True)
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    if args.archive:
        verified_archive(args.archive, spec["sha256"])
    with TemporaryDirectory() as temporary:
        first, second = (reproduce(Path(temporary) / name) for name in ("first", "second"))
        compare_runs(first, second)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    report = {
        "format": "week16-backend-reproduction-v1", "status": "ok",
        "candidate_commit": commit, "tracked_or_untracked_changes": bool(dirty),
        "checked_at": datetime.now(UTC).isoformat(), "python": platform.python_version(),
        "platform": platform.platform(),
        "dependencies": {name: version(name) for name in ("numpy", "scikit-learn", "joblib")},
        "source_sha256": sha256_file(SOURCE),
        "demo_archive": {"sha256": spec["sha256"], "verified": args.archive is not None},
        "runs": [first, second],
        "limitation": "15 synthetic observations; no Houston/EU scientific acceptance",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Backend/ML reproduction OK (not release approval): {args.output}")


if __name__ == "__main__":
    main()
