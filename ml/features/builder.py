"""Build deterministic, auditable historical feature observations."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any

from ml.features.schema import FeatureObservation, FeatureSourceRow, high_impact_proxy


def build_observation(row: FeatureSourceRow | Mapping[str, Any]) -> FeatureObservation:
    source = row if isinstance(row, FeatureSourceRow) else FeatureSourceRow.model_validate(row)
    identity = {
        "feature_schema_version": source.feature_schema_version,
        "data_pack": source.data_pack,
        "hazard_id": source.hazard_id,
        "edge_id": source.edge_id,
        "graph_version": source.graph_version,
        "impact_version": source.impact_version,
        "observation_time": source.observation_time.isoformat(),
    }
    observation_id = hashlib.sha256(
        json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload = source.model_dump()
    payload.update(
        {
            "observation_id": observation_id,
            "high_impact_proxy": high_impact_proxy(
                exposed_tonnage=source.target_exposed_tonnage,
                exposed_value_usd=source.target_exposed_value_usd,
                hazard_severity=source.hazard_severity,
                affected_edge_count=source.target_affected_edge_count,
            ),
        }
    )
    return FeatureObservation.model_validate(payload)


def build_dataset(rows: Iterable[FeatureSourceRow | Mapping[str, Any]]) -> list[FeatureObservation]:
    observations: list[FeatureObservation] = []
    seen: set[tuple[str, str, str, str, str]] = set()
    versions: set[str] = set()
    for row in rows:
        observation = build_observation(row)
        key = (
            observation.data_pack,
            observation.hazard_id,
            observation.edge_id,
            observation.graph_version,
            observation.impact_version,
        )
        if key in seen:
            raise ValueError(f"duplicate feature observation: {key}")
        seen.add(key)
        versions.add(observation.feature_schema_version)
        observations.append(observation)
    if not observations:
        raise ValueError("feature dataset must not be empty")
    if len(versions) != 1:
        raise ValueError("feature dataset must use exactly one schema version")
    return sorted(
        observations,
        key=lambda item: (item.observation_time, item.hazard_id, int(item.edge_id)),
    )
