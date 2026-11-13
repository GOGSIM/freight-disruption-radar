# Risk Factors contract

Risk Factors uses the Explanation API contract `risk-explanations-v1.md` from participant №3. The canonical fixture is `examples/risk-explanation.json`.

Use output_scale (raw-margin, log-odds, probability) and top_features ({feature, feature_value, contribution}). The previous output_space/features draft is superseded. edge_id is a canonical signed bigint decimal string. Preserve batch_fingerprint, edge_id, graph_version and model_version; callers can pass these as expected identity to validateExplanation or renderExplanation, which reject mismatches.

SHAP contributions describe uncalibrated model output in the specified scale. They are not changes in the displayed calibrated probability. Top features are a subset, not an additive reconstruction. The page remains a JSON preview; live route selection/API fetching is not implemented.

Risk Factors displays up to five factors, matching PredictionStore. Required provenance fields are validated before rendering; calibration_version may be null.
