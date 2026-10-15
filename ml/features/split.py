"""Grouped chronological split that keeps each hazard in one partition."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ml.features.schema import FeatureObservation


@dataclass(frozen=True)
class TemporalSplit:
    train: list[FeatureObservation]
    validation: list[FeatureObservation]
    test: list[FeatureObservation]

    def manifest(self) -> dict[str, object]:
        def summary(rows: list[FeatureObservation]) -> dict[str, object]:
            return {
                "rows": len(rows),
                "hazards": len({row.hazard_id for row in rows}),
                "positive": sum(row.high_impact_proxy for row in rows),
                "negative": sum(not row.high_impact_proxy for row in rows),
                "start_at": min(row.observation_time for row in rows).isoformat(),
                "end_at": max(row.observation_time for row in rows).isoformat(),
            }

        return {
            "strategy": "grouped-temporal-60-20-20",
            "train": summary(self.train),
            "validation": summary(self.validation),
            "test": summary(self.test),
        }


def grouped_temporal_split(observations: list[FeatureObservation]) -> TemporalSplit:
    if not observations:
        raise ValueError("cannot split an empty feature dataset")
    hazard_times: dict[str, datetime] = {}
    for row in observations:
        previous = hazard_times.get(row.hazard_id)
        if previous is None:
            hazard_times[row.hazard_id] = row.observation_time
        elif row.observation_time != previous:
            raise ValueError(
                "all observations for a hazard must have the same observation_time: "
                f"{row.hazard_id}"
            )
    hazards = sorted(hazard_times, key=lambda hazard: (hazard_times[hazard], hazard))
    if len(hazards) < 5:
        raise ValueError("temporal split requires at least five distinct hazards")

    train_end = max(1, int(len(hazards) * 0.6))
    validation_size = max(1, int(len(hazards) * 0.2))
    validation_end = train_end + validation_size
    if validation_end >= len(hazards):
        validation_end = len(hazards) - 1
    groups = (
        set(hazards[:train_end]),
        set(hazards[train_end:validation_end]),
        set(hazards[validation_end:]),
    )
    partitions = [[row for row in observations if row.hazard_id in group] for group in groups]
    for name, rows in zip(("train", "validation", "test"), partitions, strict=True):
        labels = {row.high_impact_proxy for row in rows}
        if labels != {False, True}:
            raise ValueError(f"{name} split must contain both target classes")
    split = TemporalSplit(*partitions)
    if max(row.observation_time for row in split.train) >= min(
        row.observation_time for row in split.validation
    ):
        raise ValueError("train and validation time ranges must not overlap")
    if max(row.observation_time for row in split.validation) >= min(
        row.observation_time for row in split.test
    ):
        raise ValueError("validation and test time ranges must not overlap")
    return split
