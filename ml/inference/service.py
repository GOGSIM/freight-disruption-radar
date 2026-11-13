"""Versioned edge-risk inference with an explicit feature repository boundary."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ml.features.schema import RiskFeatureVector, _canonical_int64
from ml.training.pipeline import ModelBundle, load_artifact


class RiskServiceUnavailable(RuntimeError):
    """Raised when no compatible trusted model is loaded."""


class RiskFeaturesUnavailable(RiskServiceUnavailable):
    """Raised when a known hazard has no completed feature calculation."""


class RiskEntityNotFound(LookupError):
    """Raised when the requested hazard is absent from the feature source."""


class RiskContextMismatch(ValueError):
    """Raised when feature, graph, impact, or model versions disagree."""


class EdgeRiskPrediction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edge_id: str
    probability: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)

    @field_validator("edge_id")
    @classmethod
    def validate_edge_id(cls, value: str) -> str:
        return _canonical_int64(value, "edge_id")


class RiskPredictionBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hazard_id: str
    data_pack: str
    graph_version: str
    impact_version: str
    feature_schema_version: str
    model_version: str
    predicted_at: datetime
    edge_risks: list[EdgeRiskPrediction]

    def overlay(self) -> dict[int, float]:
        return {int(item.edge_id): item.probability for item in self.edge_risks}


class RiskInferenceContext(BaseModel):
    """One offline inference request; no new HTTP contract is implied."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    data_pack: str
    hazard_id: str
    graph_version: str
    impact_version: str
    model_version: str | None = None


class FeatureRepository(Protocol):
    def features_for(
        self,
        *,
        data_pack: str,
        hazard_id: str,
        graph_version: str,
        impact_version: str,
    ) -> list[RiskFeatureVector]: ...


class RiskFeatureCalculation(BaseModel):
    """One versioned feature calculation, including a valid empty result."""

    model_config = ConfigDict(extra="forbid")

    graph_version: str = Field(min_length=1)
    impact_version: str = Field(min_length=1)
    status: Literal["ready", "pending", "failed"]
    unavailable_reason: str | None = None
    features: list[RiskFeatureVector] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_status(self) -> RiskFeatureCalculation:
        if self.status == "ready" and self.unavailable_reason is not None:
            raise ValueError("ready feature calculations must not have an unavailable reason")
        if self.status != "ready":
            if self.features:
                raise ValueError("incomplete feature calculations must not contain features")
            if not self.unavailable_reason:
                raise ValueError("incomplete feature calculations require an unavailable reason")
        return self


class RiskFeatureHazard(BaseModel):
    """Known hazard plus all calculation states exported for it."""

    model_config = ConfigDict(extra="forbid")

    data_pack: str = Field(min_length=1)
    hazard_id: str = Field(min_length=1)
    calculations: list[RiskFeatureCalculation] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_calculations(self) -> RiskFeatureHazard:
        contexts: set[tuple[str, str]] = set()
        for calculation in self.calculations:
            context = (calculation.graph_version, calculation.impact_version)
            if context in contexts:
                raise ValueError(f"duplicate feature calculation context: {context}")
            contexts.add(context)
            for row in calculation.features:
                if row.data_pack != self.data_pack or row.hazard_id != self.hazard_id:
                    raise ValueError("feature row identity does not match its hazard envelope")
                if (
                    row.graph_version != calculation.graph_version
                    or row.impact_version != calculation.impact_version
                ):
                    raise ValueError("feature row versions do not match their calculation envelope")
        return self


class RiskFeatureExport(BaseModel):
    """Explicit event/readiness envelope for a normalized inference export."""

    model_config = ConfigDict(extra="forbid")

    export_version: Literal["risk-feature-export-v1"]
    hazards: list[RiskFeatureHazard]

    @model_validator(mode="after")
    def validate_hazards(self) -> RiskFeatureExport:
        identities = [(item.data_pack, item.hazard_id) for item in self.hazards]
        if len(identities) != len(set(identities)):
            raise ValueError("duplicate hazard identity in risk feature export")
        return self


class JsonFeatureRepository:
    """File adapter for reproducible fixtures and external normalized exports."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        loaded = json.loads(self.path.read_text(encoding="utf-8"))
        self._export = RiskFeatureExport.model_validate(loaded)
        self._hazards = {
            (hazard.data_pack, hazard.hazard_id): {
                (calculation.graph_version, calculation.impact_version): calculation
                for calculation in hazard.calculations
            }
            for hazard in self._export.hazards
        }

    def features_for(
        self,
        *,
        data_pack: str,
        hazard_id: str,
        graph_version: str,
        impact_version: str,
    ) -> list[RiskFeatureVector]:
        calculations = self._hazards.get((data_pack, hazard_id))
        if calculations is None:
            raise RiskEntityNotFound(f"unknown hazard: {hazard_id}")
        calculation = calculations.get((graph_version, impact_version))
        if calculation is None:
            if not calculations:
                raise RiskFeaturesUnavailable(
                    f"feature calculation has not started for hazard: {hazard_id}"
                )
            available = sorted(calculations)
            raise RiskContextMismatch(
                "feature versions do not match the request; "
                f"requested=({graph_version}, {impact_version}), available={available}"
            )
        if calculation.status != "ready":
            raise RiskFeaturesUnavailable(
                f"feature calculation is {calculation.status} for hazard {hazard_id}: "
                f"{calculation.unavailable_reason}"
            )
        return calculation.features


class RiskModelService:
    def __init__(
        self,
        bundle: ModelBundle,
        repository: FeatureRepository,
        *,
        clock: Callable[[], datetime] | None = None,
        prediction_store: Any | None = None,
        artifact_metadata: dict[str, Any] | None = None,
        artifact_uri: str | None = None,
    ) -> None:
        self.bundle = bundle
        self.repository = repository
        self.clock = clock or (lambda: datetime.now(UTC))
        self.prediction_store = prediction_store
        self.artifact_metadata = artifact_metadata
        self.artifact_uri = artifact_uri
        self.approved_data_packs: set[str] = set()

    @classmethod
    def from_artifact(
        cls,
        artifact_dir: str | Path,
        repository: FeatureRepository,
        *,
        clock: Callable[[], datetime] | None = None,
        prediction_store: Any | None = None,
    ) -> RiskModelService:
        bundle, metadata = load_artifact(artifact_dir)
        return cls(bundle, repository, clock=clock, prediction_store=prediction_store,
                   artifact_metadata=metadata, artifact_uri=str(Path(artifact_dir).resolve()))

    def predict(
        self,
        *,
        data_pack: str,
        hazard_id: str,
        graph_version: str,
        impact_version: str,
        model_version: str | None = None,
    ) -> RiskPredictionBatch:
        context = RiskInferenceContext(
            data_pack=data_pack, hazard_id=hazard_id, graph_version=graph_version,
            impact_version=impact_version, model_version=model_version,
        )
        rows = self._prepare_rows(context)
        try:
            probabilities = self.bundle.predict_probabilities(rows)
        except Exception as exc:
            raise RiskServiceUnavailable(
                f"risk inference failed: {type(exc).__name__}: {exc}"
            ) from exc
        batch = self._make_batch(context, rows, probabilities)
        self._persist(batch, rows)
        return batch

    def predict_many(
        self, contexts: Sequence[RiskInferenceContext]
    ) -> list[RiskPredictionBatch]:
        """Infer multiple hazards in one model call, preserving per-hazard lineage.

        Validation and model inference finish before the first registry write. Each
        registry record retains its existing per-hazard transaction boundary.
        """
        if not contexts:
            return []
        identities = [
            (item.data_pack, item.hazard_id, item.graph_version, item.impact_version)
            for item in contexts
        ]
        if len(identities) != len(set(identities)):
            raise RiskContextMismatch("duplicate inference context")
        groups = [self._prepare_rows(item) for item in contexts]
        combined = [row for rows in groups for row in rows]
        try:
            probabilities = self.bundle.predict_probabilities(combined)
        except Exception as exc:
            raise RiskServiceUnavailable(
                f"risk inference failed: {type(exc).__name__}: {exc}"
            ) from exc
        if len(probabilities) != len(combined):
            raise RiskServiceUnavailable(
                "risk inference returned the wrong number of probabilities"
            )
        batches = []
        offset = 0
        for context, rows in zip(contexts, groups, strict=True):
            values = probabilities[offset:offset + len(rows)]
            batches.append(self._make_batch(context, rows, values))
            offset += len(rows)
        if self.prediction_store is not None:
            from ml.inference.explanations import explain_rows

            try:
                explanations = explain_rows(self.bundle, combined)
            except Exception as exc:
                raise RiskServiceUnavailable(
                    f"risk explanation failed: {type(exc).__name__}: {exc}"
                ) from exc
            offset = 0
            for batch, rows in zip(batches, groups, strict=True):
                self._persist(batch, rows, explanations[offset:offset + len(rows)])
                offset += len(rows)
        return batches

    def _prepare_rows(self, context: RiskInferenceContext) -> list[RiskFeatureVector]:
        data_pack = context.data_pack
        hazard_id = context.hazard_id
        graph_version = context.graph_version
        impact_version = context.impact_version
        if data_pack not in {"dev-mini", "osm-houston-downtown"}:
            raise RiskServiceUnavailable("Risk inference is unavailable for this data pack")
        if data_pack == "osm-houston-downtown" and data_pack not in self.approved_data_packs:
            raise RiskServiceUnavailable("Houston model and held-out features are not approved")
        if context.model_version is not None and context.model_version != self.bundle.model_version:
            raise RiskContextMismatch(
                f"requested model {context.model_version} is not loaded; "
                f"active={self.bundle.model_version}"
            )
        rows = self.repository.features_for(
            data_pack=data_pack,
            hazard_id=hazard_id,
            graph_version=graph_version,
            impact_version=impact_version,
        )
        network_releases = {row.network_release_id for row in rows}
        if len(network_releases) > 1 or (
            data_pack == "osm-houston-downtown"
            and network_releases and network_releases != {2026101201}
        ):
            raise RiskContextMismatch("feature network release mismatch")
        seen: set[str] = set()
        expected_context = (data_pack, hazard_id, graph_version, impact_version)
        for row in rows:
            actual_context = (
                row.data_pack,
                row.hazard_id,
                row.graph_version,
                row.impact_version,
            )
            if actual_context != expected_context:
                raise RiskContextMismatch(
                    "feature row context does not match the inference request: "
                    f"expected={expected_context}, actual={actual_context}"
                )
            if row.edge_id in seen:
                raise RiskContextMismatch(f"duplicate prediction edge: {row.edge_id}")
            seen.add(row.edge_id)
            if row.feature_schema_version != self.bundle.feature_schema_version:
                raise RiskContextMismatch(
                    "feature schema does not match the loaded model: "
                    f"{row.feature_schema_version} != {self.bundle.feature_schema_version}"
                )
        return rows

    def _make_batch(
        self, context: RiskInferenceContext, rows: list[RiskFeatureVector],
        probabilities: list[float],
    ) -> RiskPredictionBatch:
        edge_risks = sorted(
            (
                EdgeRiskPrediction(edge_id=row.edge_id, probability=probability)
                for row, probability in zip(rows, probabilities, strict=True)
            ),
            key=lambda item: int(item.edge_id),
        )
        batch = RiskPredictionBatch(
            hazard_id=context.hazard_id,
            data_pack=context.data_pack,
            graph_version=context.graph_version,
            impact_version=context.impact_version,
            feature_schema_version=self.bundle.feature_schema_version,
            model_version=self.bundle.model_version,
            predicted_at=self.clock(),
            edge_risks=edge_risks,
        )
        return batch

    def _persist(
        self, batch: RiskPredictionBatch, rows: list[RiskFeatureVector],
        explanations: Any | None = None,
    ) -> None:
        if self.prediction_store is None:
            return
        try:
            from ml.inference.explanations import explain_rows
            from ml.inference.identity import batch_fingerprint

            if self.artifact_metadata is None or self.artifact_uri is None:
                raise ValueError("trusted artifact metadata is unavailable")
            self.prediction_store.record(
                batch, rows,
                explain_rows(self.bundle, rows) if explanations is None else explanations,
                self.artifact_metadata, self.artifact_uri, batch_fingerprint(batch),
            )
        except Exception as exc:
            raise RiskServiceUnavailable(
                f"prediction lineage could not be persisted: {type(exc).__name__}"
            ) from exc

    def explain(self, fingerprint: str, edge_id: str) -> dict[str, Any] | None:
        if self.prediction_store is None:
            raise RiskServiceUnavailable("prediction registry is unavailable")
        try:
            return self.prediction_store.explanation(fingerprint, edge_id)
        except Exception as exc:
            raise RiskServiceUnavailable("stored explanation is unavailable") from exc


class UnavailableRiskService:
    def __init__(self, reason: str) -> None:
        self.reason = reason

    def predict(self, **_kwargs: object) -> RiskPredictionBatch:
        raise RiskServiceUnavailable(self.reason)

    def explain(self, _fingerprint: str, _edge_id: str) -> dict[str, Any] | None:
        raise RiskServiceUnavailable(self.reason)
