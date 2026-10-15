"""Application wiring for the trusted ML risk service."""

from __future__ import annotations

from pathlib import Path

from backend.app.settings import env_value
from ml.inference.service import JsonFeatureRepository, RiskModelService, UnavailableRiskService


def build_risk_service() -> RiskModelService | UnavailableRiskService:
    root = env_value("MODEL_ROOT")
    model_version = env_value("RISK_MODEL_VERSION")
    features_path = env_value("RISK_FEATURES_PATH")
    if not root or not model_version:
        return UnavailableRiskService(
            "MODEL_ROOT and RISK_MODEL_VERSION must identify a trusted model artifact"
        )
    if not features_path:
        return UnavailableRiskService("RISK_FEATURES_PATH is not configured")
    if Path(model_version).name != model_version or model_version in {".", ".."}:
        return UnavailableRiskService("RISK_MODEL_VERSION must be a single artifact directory name")
    artifact_dir = Path(root) / model_version
    try:
        repository = JsonFeatureRepository(features_path)
        service = RiskModelService.from_artifact(artifact_dir, repository)
    except Exception as exc:
        reason = f"risk model could not be loaded: {type(exc).__name__}: {exc}"
        return UnavailableRiskService(reason)
    if service.bundle.model_version != model_version:
        return UnavailableRiskService(
            "configured RISK_MODEL_VERSION does not match the trusted model metadata"
        )
    return service
