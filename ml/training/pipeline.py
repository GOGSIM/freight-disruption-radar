"""Week 6–7 baseline, model comparison, and trusted artifact handling."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from typing import Any

from ml.features.schema import (
    CATEGORICAL_FEATURES,
    FeatureObservation,
    RiskFeatureVector,
    predictor_names,
)
from ml.features.split import grouped_temporal_split

MODEL_FILENAME = "model.joblib"
METADATA_FILENAME = "metadata.json"
MODEL_NAMES = ("logistic_regression", "random_forest", "xgboost")
CONFIG_PATH = Path(__file__).resolve().parents[1] / "configs" / "week-6-7-v1.json"


@dataclass
class FeaturePreprocessor:
    schema_version: str
    numeric_names: tuple[str, ...]
    categorical_names: tuple[str, ...]
    numeric_medians: dict[str, float]
    categories: dict[str, tuple[str, ...]]

    @classmethod
    def fit(cls, rows: list[FeatureObservation]) -> FeaturePreprocessor:
        if not rows:
            raise ValueError("cannot fit preprocessing on an empty dataset")
        version = rows[0].feature_schema_version
        if any(row.feature_schema_version != version for row in rows):
            raise ValueError("preprocessing requires one feature schema version")
        selected = predictor_names(version)
        numeric_names = tuple(name for name in selected if name not in CATEGORICAL_FEATURES)
        medians: dict[str, float] = {}
        for name in numeric_names:
            values = [float(value) for row in rows if (value := getattr(row, name)) is not None]
            if not values:
                raise ValueError(f"numeric feature has no observed values: {name}")
            medians[name] = float(median(values))
        categories = {
            name: tuple(sorted({str(getattr(row, name)) for row in rows}))
            for name in CATEGORICAL_FEATURES
        }
        return cls(version, numeric_names, CATEGORICAL_FEATURES, medians, categories)

    @property
    def output_names(self) -> tuple[str, ...]:
        encoded = tuple(
            f"{name}={category}"
            for name in self.categorical_names
            for category in self.categories[name]
        )
        return self.numeric_names + encoded

    def transform(self, rows: list[RiskFeatureVector]) -> Any:
        try:
            import numpy as np
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
            raise RuntimeError("numpy is required for ML preprocessing") from exc
        matrix: list[list[float]] = []
        for row in rows:
            if row.feature_schema_version != self.schema_version:
                detail = (
                    f"feature schema mismatch: {row.feature_schema_version} "
                    f"!= {self.schema_version}"
                )
                raise ValueError(
                    detail
                )
            values = [
                self.numeric_medians[name]
                if getattr(row, name) is None
                else float(getattr(row, name))
                for name in self.numeric_names
            ]
            for name in self.categorical_names:
                current = str(getattr(row, name))
                values.extend(float(current == category) for category in self.categories[name])
            matrix.append(values)
        return np.asarray(matrix, dtype=float)


@dataclass
class ModelBundle:
    model_name: str
    model_version: str
    config_version: str
    feature_schema_version: str
    preprocessor: FeaturePreprocessor
    estimator: Any
    calibrator: Any | None = None
    calibration_version: str | None = None
    decision_threshold: float | None = None

    def predict_probabilities(self, rows: list[RiskFeatureVector]) -> list[float]:
        if not rows:
            return []
        matrix = self.preprocessor.transform(rows)
        values = self.estimator.predict_proba(matrix)[:, 1]
        if self.calibrator is not None:
            import numpy as np

            clipped = np.clip(values, 1e-12, 1 - 1e-12)
            logits = np.log(clipped / (1 - clipped)).reshape(-1, 1)
            values = self.calibrator.predict_proba(logits)[:, 1]
        probabilities = [float(value) for value in values]
        if any(not math.isfinite(value) or not 0.0 <= value <= 1.0 for value in probabilities):
            raise ValueError("model returned a non-finite or out-of-range probability")
        return probabilities


@dataclass(frozen=True)
class CandidateResult:
    model_name: str
    validation_metrics: dict[str, float | None]


@dataclass(frozen=True)
class ComparisonResult:
    winner: ModelBundle
    candidates: tuple[CandidateResult, ...]
    test_metrics: dict[str, float | None]
    split_manifest: dict[str, object]

    def report(self) -> dict[str, object]:
        return {
            "selection": "highest validation average_precision, then lowest brier_score",
            "winner": self.winner.model_name,
            "model_version": self.winner.model_version,
            "feature_schema_version": self.winner.feature_schema_version,
            "candidates": [
                {
                    "model_name": item.model_name,
                    "validation_metrics": item.validation_metrics,
                }
                for item in self.candidates
            ],
            "test_metrics": self.test_metrics,
            "split": self.split_manifest,
        }


def train_and_compare(
    observations: list[FeatureObservation],
    *,
    candidates: tuple[str, ...] = MODEL_NAMES,
    dataset_sha256: str,
) -> ComparisonResult:
    unknown = set(candidates).difference(MODEL_NAMES)
    if unknown:
        raise ValueError(f"unknown model candidates: {sorted(unknown)}")
    split = grouped_temporal_split(observations)
    results: list[tuple[CandidateResult, ModelBundle]] = []
    for model_name in candidates:
        bundle = _fit_bundle(model_name, split.train, dataset_sha256)
        metrics = _metrics(bundle, split.validation)
        results.append((CandidateResult(model_name, metrics), bundle))
    selected = min(
        results,
        key=lambda item: _candidate_selection_key(item[0]),
    )
    final_training_rows = split.train + split.validation
    winner = _fit_bundle(selected[0].model_name, final_training_rows, dataset_sha256)
    return ComparisonResult(
        winner=winner,
        candidates=tuple(result for result, _bundle in results),
        test_metrics=_metrics(winner, split.test),
        split_manifest=split.manifest(),
    )


def _candidate_selection_key(result: CandidateResult) -> tuple[float, float, int]:
    average_precision = result.validation_metrics["average_precision"]
    brier_score = result.validation_metrics["brier_score"]
    return (
        -float(0.0 if average_precision is None else average_precision),
        float(math.inf if brier_score is None else brier_score),
        MODEL_NAMES.index(result.model_name),
    )


def train_baseline(
    observations: list[FeatureObservation], *, dataset_sha256: str
) -> ComparisonResult:
    return train_and_compare(
        observations,
        candidates=("logistic_regression",),
        dataset_sha256=dataset_sha256,
    )


def save_artifact(
    bundle: ModelBundle,
    target_dir: str | Path,
    *,
    dataset_sha256: str,
    report: dict[str, object],
) -> dict[str, object]:
    try:
        import joblib
    except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("joblib is required to save ML artifacts") from exc
    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)
    artifact_path = target / MODEL_FILENAME
    joblib.dump(bundle, artifact_path)
    artifact_sha256 = sha256_file(artifact_path)
    metadata: dict[str, object] = {
        "artifact_file": MODEL_FILENAME,
        "artifact_sha256": artifact_sha256,
        "created_at": datetime.now(UTC).isoformat(),
        "dataset_sha256": dataset_sha256,
        "feature_schema_version": bundle.feature_schema_version,
        "model_name": bundle.model_name,
        "model_version": bundle.model_version,
        "config_version": bundle.config_version,
        "predictor_names": list(predictor_names(bundle.feature_schema_version)),
        "training_cutoff_at": _training_cutoff(report),
        "transformed_feature_names": list(bundle.preprocessor.output_names),
        "report": report,
    }
    if bundle.calibrator is not None:
        metadata["calibration_version"] = bundle.calibration_version
        metadata["decision_threshold"] = bundle.decision_threshold
    (target / METADATA_FILENAME).write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return metadata


def load_artifact(target_dir: str | Path) -> tuple[ModelBundle, dict[str, Any]]:
    try:
        import joblib
    except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("joblib is required to load ML artifacts") from exc
    target = Path(target_dir)
    metadata = json.loads((target / METADATA_FILENAME).read_text(encoding="utf-8"))
    if metadata.get("artifact_file") != MODEL_FILENAME:
        raise ValueError("model metadata references an unexpected artifact file")
    artifact_path = target / MODEL_FILENAME
    actual_sha256 = sha256_file(artifact_path)
    if actual_sha256 != metadata.get("artifact_sha256"):
        raise ValueError("model artifact checksum mismatch")
    bundle = joblib.load(artifact_path)
    if not isinstance(bundle, ModelBundle):
        raise ValueError("model artifact does not contain a ModelBundle")
    if bundle.model_version != metadata.get("model_version"):
        raise ValueError("model artifact version does not match metadata")
    if bundle.config_version != metadata.get("config_version"):
        raise ValueError("model config version does not match metadata")
    if bundle.feature_schema_version != metadata.get("feature_schema_version"):
        raise ValueError("model feature schema does not match metadata")
    if list(predictor_names(bundle.feature_schema_version)) != metadata.get("predictor_names"):
        raise ValueError("model predictor order does not match metadata")
    if bundle.calibration_version != metadata.get("calibration_version"):
        raise ValueError("model calibration version does not match metadata")
    if bundle.decision_threshold != metadata.get("decision_threshold"):
        raise ValueError("model decision threshold does not match metadata")
    return bundle, metadata


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _fit_bundle(
    model_name: str,
    rows: list[FeatureObservation],
    dataset_sha256: str,
) -> ModelBundle:
    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
    except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("scikit-learn is required for ML training") from exc

    config = _load_model_config()
    config_version = str(config["config_version"])
    random_state = int(config["random_state"])
    model_params = dict(config["models"][model_name])
    preprocessor = FeaturePreprocessor.fit(rows)
    matrix = preprocessor.transform(rows)
    labels = [int(row.high_impact_proxy) for row in rows]
    if set(labels) != {0, 1}:
        raise ValueError("training data must contain both target classes")
    if model_name == "logistic_regression":
        estimator = make_pipeline(
            StandardScaler(),
            LogisticRegression(random_state=random_state, **model_params),
        )
    elif model_name == "random_forest":
        estimator = RandomForestClassifier(random_state=random_state, **model_params)
    elif model_name == "xgboost":
        try:
            from xgboost import XGBClassifier
        except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
            raise RuntimeError("xgboost is required for the Week 7 experiment") from exc
        estimator = XGBClassifier(random_state=random_state, **model_params)
    else:  # pragma: no cover - guarded by public entry point
        raise ValueError(f"unknown model: {model_name}")
    estimator.fit(matrix, labels)
    version_seed = json.dumps(
        {
            "dataset_sha256": dataset_sha256,
            "feature_schema_version": rows[0].feature_schema_version,
            "config_version": config_version,
            "model_params": model_params,
            "model_name": model_name,
            "random_state": random_state,
        },
        sort_keys=True,
    )
    suffix = hashlib.sha256(version_seed.encode("utf-8")).hexdigest()[:12]
    return ModelBundle(
        model_name=model_name,
        model_version=f"{model_name}-{rows[0].feature_schema_version}-{suffix}",
        config_version=config_version,
        feature_schema_version=rows[0].feature_schema_version,
        preprocessor=preprocessor,
        estimator=estimator,
    )


def _load_model_config() -> dict[str, Any]:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if set(config.get("models", {})) != set(MODEL_NAMES):
        raise ValueError("model config must define exactly the supported candidates")
    return config


def _training_cutoff(report: dict[str, object]) -> str:
    try:
        split = report["split"]
        if not isinstance(split, dict):
            raise TypeError
        validation = split["validation"]
        if not isinstance(validation, dict):
            raise TypeError
        cutoff = validation["end_at"]
        if not isinstance(cutoff, str):
            raise TypeError
        return cutoff
    except (KeyError, TypeError) as exc:
        raise ValueError("training report does not contain the selected-data cutoff") from exc


def _metrics(bundle: ModelBundle, rows: list[FeatureObservation]) -> dict[str, float | None]:
    try:
        from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
    except ModuleNotFoundError as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("scikit-learn is required for ML evaluation") from exc
    labels = [int(row.high_impact_proxy) for row in rows]
    probabilities = bundle.predict_probabilities(rows)
    return {
        "average_precision": float(average_precision_score(labels, probabilities)),
        "brier_score": float(brier_score_loss(labels, probabilities)),
        "roc_auc": float(roc_auc_score(labels, probabilities)) if len(set(labels)) == 2 else None,
    }
