# Risk explanation v1 — proposed

Payload: edge_id (decimal string), model_version (string), probability (finite number 0–1), output_space (raw or probability), base_value (finite number), features (array of {name: nonempty unique string, contribution: finite number}). IDs remain strings to preserve bigint precision.

The producer must additionally bind the response to prediction ID, run ID, network release, graph version and risk version. The preview consumes an explicitly supplied payload; it does not query or select production predictions. Empty features means no explanation available, never zero risk. Contributions are SHAP values in the stated output space; they are not causal effects or percentage-point changes unless the producer explicitly uses probability space. Top-10 display is not a complete additive decomposition.
