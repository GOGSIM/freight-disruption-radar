"""Application wiring for the trusted ML risk service."""

from __future__ import annotations

import logging
from pathlib import Path

from backend.app.settings import env_value, psycopg_database_url
from ml.inference.postgres import PostgresFeatureRepository
from ml.inference.service import JsonFeatureRepository, RiskModelService, UnavailableRiskService

logger = logging.getLogger(__name__)


def build_risk_service() -> RiskModelService | UnavailableRiskService:
    artifact_path = env_value("RISK_ARTIFACT_DIR")
    root = env_value("MODEL_ROOT")
    model_version = env_value("RISK_MODEL_VERSION")
    feature_source = env_value("RISK_FEATURE_SOURCE") or "json"
    features_path = env_value("RISK_FEATURES_PATH")
    if artifact_path:
        artifact_dir = Path(artifact_path)
    elif root and model_version:
        if Path(model_version).name != model_version or model_version in {".", ".."}:
            return UnavailableRiskService(
                "RISK_MODEL_VERSION must be a single artifact directory name"
            )
        artifact_dir = Path(root) / model_version
    else:
        return UnavailableRiskService(
            "RISK_ARTIFACT_DIR or MODEL_ROOT with RISK_MODEL_VERSION must identify "
            "a trusted model artifact"
        )

    try:
        if feature_source == "json":
            if not features_path:
                return UnavailableRiskService("RISK_FEATURES_PATH is not configured")
            repository = JsonFeatureRepository(features_path)
        elif feature_source == "postgres":
            database_url = psycopg_database_url()
            if not database_url:
                return UnavailableRiskService(
                    "DATABASE_URL is required when RISK_FEATURE_SOURCE=postgres"
                )
            repository = PostgresFeatureRepository(database_url)
        else:
            return UnavailableRiskService("RISK_FEATURE_SOURCE must be json or postgres")
        service = RiskModelService.from_artifact(artifact_dir, repository)
    except Exception:
        logger.exception("Risk model service could not be initialized")
        return UnavailableRiskService("risk model artifact or feature source is unavailable")
    if model_version is not None and service.bundle.model_version != model_version:
        return UnavailableRiskService(
            "configured RISK_MODEL_VERSION does not match the trusted model metadata"
        )
    return service
