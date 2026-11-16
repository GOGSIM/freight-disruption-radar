"""Validation-only error analysis for a frozen W12 Houston model."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from ml.features.schema import FeatureObservation
from ml.training.pipeline import ModelBundle
from ml.training.week12 import _f1_threshold


def _confusion(labels: list[bool], probabilities: list[float], threshold: float) -> dict:
    counts = Counter(
        ("tp" if label else "fp") if probability >= threshold else ("fn" if label else "tn")
        for label, probability in zip(labels, probabilities, strict=True)
    )
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "rows": len(labels), "tp": tp, "fp": fp, "fn": fn, "tn": counts["tn"],
        "precision": precision, "recall": recall, "f1": f1,
    }


def validation_error_report(
    bundle: ModelBundle, rows: list[FeatureObservation]
) -> dict[str, Any]:
    """Inspect validation predictions; never use held-out test rows to tune."""
    if not rows:
        raise ValueError("validation rows are required")
    if bundle.decision_threshold is None:
        raise ValueError("model has no frozen decision threshold")
    probabilities = bundle.predict_probabilities(rows)
    selected_f1, selected_threshold = _f1_threshold(bundle, rows)
    threshold = bundle.decision_threshold
    groups: dict[str, dict[str, list[int]]] = {
        "hazard_type": defaultdict(list), "road_class": defaultdict(list)
    }
    for index, row in enumerate(rows):
        groups["hazard_type"][row.hazard_type].append(index)
        groups["road_class"][row.road_class].append(index)
    labels = [row.high_impact_proxy for row in rows]
    slices = {
        dimension: {
            value: _confusion(
                [labels[index] for index in indices],
                [probabilities[index] for index in indices], threshold,
            )
            for value, indices in sorted(values.items())
        }
        for dimension, values in groups.items()
    }
    return {
        "partition": "validation",
        "target": "high_impact_proxy",
        "model_version": bundle.model_version,
        "calibration_version": bundle.calibration_version,
        "frozen_threshold": threshold,
        "validation_f1_optimum": {
            "threshold": selected_threshold, "f1": selected_f1,
        },
        "threshold_matches_w12": threshold == selected_threshold,
        "overall": _confusion(labels, probabilities, threshold),
        "slices": slices,
        "errors": [
            {"hazard_id": row.hazard_id, "edge_id": row.edge_id,
             "label": bool(label), "probability": probability,
             "hazard_type": row.hazard_type, "road_class": row.road_class}
            for row, label, probability in zip(rows, labels, probabilities, strict=True)
            if (probability >= threshold) != label
        ],
    }
