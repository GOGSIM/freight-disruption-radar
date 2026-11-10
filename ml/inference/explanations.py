"""Per-edge model contributions, kept separate from calibration and manual overrides."""

from __future__ import annotations

import math
from dataclasses import dataclass

from ml.features.schema import RiskFeatureVector
from ml.training.pipeline import ModelBundle


@dataclass(frozen=True)
class RawExplanation:
    edge_id: str
    method: str
    output_scale: str
    base_value: float
    factors: list[dict[str, float | str]]


def explain_rows(bundle: ModelBundle, rows: list[RiskFeatureVector]) -> list[RawExplanation]:
    """Return all contributions; the API may display a ranked subset."""
    if not rows:
        return []
    import numpy as np

    matrix = bundle.preprocessor.transform(rows)
    names = bundle.preprocessor.output_names
    if bundle.model_name == "xgboost":
        from xgboost import DMatrix

        contributions = bundle.estimator.get_booster().predict(
            DMatrix(matrix, feature_names=list(names)), pred_contribs=True
        )
        bases = contributions[:, -1]
        values = contributions[:, :-1]
        method, scale = "tree-shap", "raw-margin"
    elif bundle.model_name == "logistic_regression":
        scaler = bundle.estimator.steps[0][1]
        classifier = bundle.estimator.steps[-1][1]
        values = scaler.transform(matrix) * classifier.coef_[0]
        bases = np.full(len(rows), float(classifier.intercept_[0]))
        method, scale = "linear-shap", "log-odds"
    elif bundle.model_name == "random_forest":
        try:
            import shap
        except ModuleNotFoundError as exc:
            raise RuntimeError("shap is required to explain a selected random forest") from exc
        explainer = shap.TreeExplainer(bundle.estimator)
        raw = explainer.shap_values(matrix)
        values = raw[1] if isinstance(raw, list) else raw[:, :, 1]
        base = explainer.expected_value
        bases = np.full(len(rows), float(base[1] if isinstance(base, (list, np.ndarray)) else base))
        method, scale = "tree-shap", "probability"
    else:
        raise ValueError(f"unsupported explanation model: {bundle.model_name}")
    result = []
    for index, row in enumerate(rows):
        factors = [
            {"feature": name, "feature_value": float(matrix[index, column]),
             "contribution": float(values[index, column])}
            for column, name in enumerate(names)
        ]
        if not math.isfinite(float(bases[index])) or any(
            not math.isfinite(float(item["contribution"])) for item in factors
        ):
            raise ValueError("non-finite model explanation")
        factors.sort(key=lambda item: (-abs(float(item["contribution"])), str(item["feature"])))
        result.append(RawExplanation(row.edge_id, method, scale, float(bases[index]), factors))
    return result
