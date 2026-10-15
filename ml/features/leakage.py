"""Mechanical leakage checks for versioned feature datasets."""

from __future__ import annotations

from dataclasses import dataclass

from ml.features.schema import FeatureObservation, predictor_names

FORBIDDEN_PREDICTORS = {
    "high_impact_proxy",
    "target_exposed_tonnage",
    "target_exposed_value_usd",
    "target_affected_edge_count",
    "end_at",
    "post_event_loss",
    "route_assignment_status",
}


@dataclass(frozen=True)
class LeakageAudit:
    ok: bool
    row_count: int
    feature_schema_version: str
    predictor_names: tuple[str, ...]
    issues: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "row_count": self.row_count,
            "feature_schema_version": self.feature_schema_version,
            "predictor_names": list(self.predictor_names),
            "issues": list(self.issues),
        }


def audit_leakage(observations: list[FeatureObservation]) -> LeakageAudit:
    if not observations:
        raise ValueError("cannot audit an empty feature dataset")
    version = observations[0].feature_schema_version
    features = predictor_names(version)
    issues: list[str] = []
    if any(item.feature_schema_version != version for item in observations):
        issues.append("mixed feature schema versions")
    leaked = sorted(FORBIDDEN_PREDICTORS.intersection(features))
    if leaked:
        issues.append(f"forbidden predictors selected: {', '.join(leaked)}")
    for item in observations:
        if item.feature_cutoff_at != item.observation_time:
            issues.append(f"{item.observation_id}: cutoff differs from observation time")
        if item.freight_feature_at and item.freight_feature_at > item.feature_cutoff_at:
            issues.append(f"{item.observation_id}: post-cutoff freight feature")
    return LeakageAudit(
        ok=not issues,
        row_count=len(observations),
        feature_schema_version=version,
        predictor_names=features,
        issues=tuple(issues),
    )
