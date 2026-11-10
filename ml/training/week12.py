"""Audited four-way temporal evaluation for the Week 12 proxy-risk model."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ml.features.leakage import audit_leakage
from ml.features.schema import FeatureObservation
from ml.training.pipeline import (
    MODEL_NAMES,
    CandidateResult,
    ModelBundle,
    _candidate_selection_key,
    _fit_bundle,
    _metrics,
    sha256_file,
)

HOUSTON_PACK = "osm-houston-downtown"
HOUSTON_GRAPH = "osm-houston-downtown-20261012"
HOUSTON_NETWORK = 2026101201
HOUSTON_SNAPSHOT_AT = datetime(2026, 10, 12, 7, 58, 33, tzinfo=UTC)


@dataclass(frozen=True)
class FourWaySplit:
    train: list[FeatureObservation]
    calibration: list[FeatureObservation]
    validation: list[FeatureObservation]
    test: list[FeatureObservation]

    def manifest(self) -> dict[str, dict[str, object]]:
        def describe(rows: list[FeatureObservation]) -> dict[str, object]:
            return {
                "rows": len(rows),
                "hazards": len({row.hazard_id for row in rows}),
                "positive": sum(row.high_impact_proxy for row in rows),
                "negative": sum(not row.high_impact_proxy for row in rows),
                "start_at": min(row.observation_time for row in rows).isoformat(),
                "end_at": max(row.observation_time for row in rows).isoformat(),
            }

        return {name: describe(getattr(self, name)) for name in (
            "train", "calibration", "validation", "test"
        )}


def validate_export(
    dataset: str | Path, manifest_path: str | Path, rows: list[FeatureObservation]
) -> dict[str, Any]:
    """Reject an export without source, release, graph, and cutoff evidence."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("export manifest must be an object")
    required = {
        "data_pack", "graph_version", "network_release_id", "dataset_sha256",
        "row_count", "source", "retrieved_at", "source_release_ids",
        "provenance_kind", "upstream_version",
    }
    if required - manifest.keys():
        raise ValueError(f"export manifest is incomplete: {sorted(required - manifest.keys())}")
    if (manifest["data_pack"], manifest["graph_version"], manifest["network_release_id"]) != (
        HOUSTON_PACK, HOUSTON_GRAPH, HOUSTON_NETWORK
    ):
        raise ValueError("export does not match the routable Houston snapshot")
    if manifest["dataset_sha256"] != sha256_file(dataset) or manifest["row_count"] != len(rows):
        raise ValueError("export checksum or row count mismatch")
    if not isinstance(manifest["source"], str) or not manifest["source"].strip():
        raise ValueError("export source is missing")
    if manifest["provenance_kind"] != "external" or not str(
        manifest["upstream_version"]
    ).strip():
        raise ValueError("Houston export needs external source provenance")
    if not isinstance(manifest["retrieved_at"], str) or not manifest["retrieved_at"].strip():
        raise ValueError("export retrieval time is missing")
    try:
        retrieved_at = datetime.fromisoformat(manifest["retrieved_at"])
    except ValueError as exc:
        raise ValueError("export retrieval time is invalid") from exc
    if retrieved_at.tzinfo is None:
        raise ValueError("export retrieval time must include a timezone")
    if rows and retrieved_at < max(row.observation_time for row in rows):
        raise ValueError("export retrieval precedes a claimed observation")
    releases = manifest["source_release_ids"]
    if not isinstance(releases, list) or not releases or not all(type(x) is int for x in releases):
        raise ValueError("export source releases are invalid")
    observed_releases = {release for row in rows for release in row.source_release_ids}
    if not observed_releases.issubset(set(releases)):
        raise ValueError("feature rows reference unlisted source releases")
    if not rows or any(
        (row.data_pack, row.graph_version, row.network_release_id)
        != (HOUSTON_PACK, HOUSTON_GRAPH, HOUSTON_NETWORK)
        for row in rows
    ):
        raise ValueError("feature rows do not match the Houston export")
    if any(row.feature_schema_version != "risk-features-v1" for row in rows):
        raise ValueError("Houston export requires risk-features-v1")
    if any(row.baseline_tonnage is None or row.commodity_count is None for row in rows):
        raise ValueError("Houston freight coverage is incomplete")
    if any(row.observation_time < HOUSTON_SNAPSHOT_AT for row in rows):
        raise ValueError("historical observations precede the published Houston road snapshot")
    graph_csv = (
        Path(__file__).resolve().parents[2]
        / "data/sample/osm-houston-downtown/road_edges.csv"
    )
    with graph_csv.open(encoding="utf-8", newline="") as source:
        known_edges = {item["edge_id"] for item in csv.DictReader(source)}
    if any(row.edge_id not in known_edges for row in rows):
        raise ValueError("export references edges outside the Houston graph")
    identities = [(row.hazard_id, row.edge_id) for row in rows]
    if len(identities) != len(set(identities)):
        raise ValueError("duplicate hazard and directed edge observations")
    if any(not row.hazard_id.startswith(f"{HOUSTON_PACK}:") for row in rows):
        raise ValueError("hazard identity does not match the Houston pack")
    audit = audit_leakage(rows)
    if not audit.ok:
        raise ValueError(f"export failed leakage audit: {audit.as_dict()}")
    return manifest


def four_way_temporal_split(rows: list[FeatureObservation]) -> FourWaySplit:
    times = {}
    for row in rows:
        old = times.setdefault(row.hazard_id, row.observation_time)
        if old != row.observation_time:
            raise ValueError("one hazard has multiple observation times")
    hazards = sorted(times, key=lambda hazard: (times[hazard], hazard))
    if len(hazards) < 12:
        raise ValueError("four-way temporal split needs at least 12 hazards")
    n = len(hazards)
    cuts = (n // 2, n // 2 + max(2, n * 15 // 100))
    cuts += (cuts[1] + max(2, n * 15 // 100),)
    if cuts[2] >= n:
        raise ValueError("not enough hazards for a separate test partition")
    groups = (hazards[:cuts[0]], hazards[cuts[0]:cuts[1]],
              hazards[cuts[1]:cuts[2]], hazards[cuts[2]:])
    partitions = [
        [row for row in rows if row.hazard_id in set(group)] for group in groups
    ]
    for name, part in zip(("train", "calibration", "validation", "test"), partitions, strict=True):
        if {row.high_impact_proxy for row in part} != {False, True}:
            raise ValueError(f"{name} needs both target classes")
    for earlier, later in zip(partitions, partitions[1:], strict=False):
        if max(row.observation_time for row in earlier) >= min(
            row.observation_time for row in later
        ):
            raise ValueError("temporal partitions overlap")
    return FourWaySplit(*partitions)


def _fit_sigmoid(bundle: ModelBundle, rows: list[FeatureObservation]):
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    raw = np.asarray(bundle.estimator.predict_proba(bundle.preprocessor.transform(rows))[:, 1])
    raw = np.clip(raw, 1e-12, 1 - 1e-12)
    logits = np.log(raw / (1 - raw)).reshape(-1, 1)
    calibrator = LogisticRegression(solver="liblinear", random_state=42)
    calibrator.fit(logits, [int(row.high_impact_proxy) for row in rows])
    return calibrator


def _f1_threshold(bundle: ModelBundle, rows: list[FeatureObservation]) -> tuple[float, float]:
    from sklearn.metrics import f1_score

    probabilities = bundle.predict_probabilities(rows)
    labels = [row.high_impact_proxy for row in rows]
    options = sorted({0.0, 1.0, *probabilities})
    return max(
        ((float(f1_score(labels, [value >= threshold for value in probabilities])), threshold)
         for threshold in options),
        key=lambda result: (result[0], result[1]),
    )


@dataclass(frozen=True)
class Week12Result:
    winner: ModelBundle
    candidates: tuple[CandidateResult, ...]
    split: FourWaySplit
    threshold_f1: float
    test_metrics: dict[str, float | None]

    def report(self) -> dict[str, object]:
        return {
            "target": "high_impact_proxy",
            "selection": "validation average_precision desc, brier_score asc, stable model order",
            "winner": self.winner.model_name,
            "model_version": self.winner.model_version,
            "calibration_version": self.winner.calibration_version,
            "decision_threshold": self.winner.decision_threshold,
            "validation_f1": self.threshold_f1,
            "candidates": [
                {"model_name": result.model_name, "validation_metrics": result.validation_metrics}
                for result in self.candidates
            ],
            "test_metrics": self.test_metrics,
            "split": self.split.manifest(),
        }


def train_week12(
    rows: list[FeatureObservation], *, dataset_sha256: str,
    candidates: tuple[str, ...] = MODEL_NAMES,
) -> Week12Result:
    from sklearn.metrics import f1_score, precision_score, recall_score

    split = four_way_temporal_split(rows)
    if not candidates or set(candidates) - set(MODEL_NAMES):
        raise ValueError("unknown Week 12 model candidate")
    candidate_results = []
    for name in candidates:
        bundle = _fit_bundle(name, split.train, dataset_sha256)
        bundle.calibrator = _fit_sigmoid(bundle, split.calibration)
        bundle.calibration_version = "platt-logit-v1"
        candidate_results.append(
            (CandidateResult(name, _metrics(bundle, split.validation)), bundle)
        )
    _selected, winner = min(candidate_results, key=lambda item: _candidate_selection_key(item[0]))
    f1, threshold = _f1_threshold(winner, split.validation)
    winner.decision_threshold = threshold
    seed = json.dumps({"model": winner.model_version, "calibration": winner.calibration_version,
                       "threshold": threshold, "dataset": dataset_sha256}, sort_keys=True)
    winner.model_version += "-w12-" + hashlib.sha256(seed.encode()).hexdigest()[:12]
    labels = [row.high_impact_proxy for row in split.test]
    predicted = [value >= threshold for value in winner.predict_probabilities(split.test)]
    test_metrics = _metrics(winner, split.test)
    test_metrics.update({
        "f1": float(f1_score(labels, predicted)),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
    })
    return Week12Result(winner, tuple(item[0] for item in candidate_results), split, f1,
                        test_metrics)
