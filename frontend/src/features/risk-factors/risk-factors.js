const canonicalId = value => typeof value === "string" && value.length <= 20
  && /^(?:0|[1-9][0-9]*|-[1-9][0-9]*)$/.test(value)
  && BigInt(value) >= -(2n ** 63n) && BigInt(value) < 2n ** 63n;

const nonempty = value => typeof value === "string" && value.trim().length > 0;
const timestamp = value => typeof value === "string"
  && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value)
  && Number.isFinite(Date.parse(value));

export function contributionLabel(value, scale) {
  const target = {"raw-margin": "raw model margin", "log-odds": "model log odds", probability: "uncalibrated model probability"}[scale];
  return `${value > 0 ? "increases" : value < 0 ? "decreases" : "neutral contribution to"} ${target}`;
}

export function validateExplanation(data, expected = {}) {
  if (!data || !Number.isFinite(data.probability) || data.probability < 0 || data.probability > 1
      || !Number.isFinite(data.base_value) || !["raw-margin", "log-odds", "probability"].includes(data.output_scale)
      || !Array.isArray(data.top_features) || typeof data.model_version !== "string"
      || !canonicalId(data.edge_id) || !data.model_version.trim()
      || typeof data.batch_fingerprint !== "string" || !/^[0-9a-f]{64}$/.test(data.batch_fingerprint)
      || typeof data.graph_version !== "string" || !data.graph_version.trim()
      || !["tree-shap", "linear-shap"].includes(data.method)) throw new Error("Invalid explanation");
  for (const key of ["batch_fingerprint", "edge_id", "graph_version", "model_version"]) {
    if (expected[key] !== undefined && data[key] !== expected[key]) throw new Error("Explanation identity mismatch");
  }
  if (!["data_pack", "hazard_id", "impact_version", "feature_schema_version"].every(key => nonempty(data[key]))
      || !Number.isSafeInteger(data.network_release_id)
      || !(data.calibration_version === null || nonempty(data.calibration_version))
      || !timestamp(data.predicted_at) || !timestamp(data.feature_cutoff_at)
      || !Array.isArray(data.source_release_ids) || !data.source_release_ids.every(Number.isSafeInteger)) {
    throw new Error("Invalid explanation provenance");
  }
  const names = new Set();
  for (const feature of data.top_features) {
    if (!feature || typeof feature.feature !== "string" || !feature.feature.trim()
        || names.has(feature.feature) || !Number.isFinite(feature.contribution) || !Number.isFinite(feature.feature_value)) {
      throw new Error("Invalid risk factor");
    }
    names.add(feature.feature);
  }
  return { ...data, top_features: data.top_features.slice().sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)) };
}

export function renderExplanation(root, payload, expected = {}) {
  const data = validateExplanation(payload, expected);
  root.replaceChildren();
  const summary = document.createElement("p");
  summary.textContent = `Edge ${data.edge_id} · Model ${data.model_version} · Calibrated risk ${(data.probability * 100).toFixed(1)}%`;
  root.append(summary);
  const scale = document.createElement("p");
  scale.textContent = `SHAP contributions (${data.output_scale}); baseline ${data.base_value}. Contributions explain the uncalibrated model output, not changes in calibrated risk or causality. Up to five top factors are shown; this is a subset. Graph ${data.graph_version} · Batch ${data.batch_fingerprint}.`;
  root.append(scale);
  const list = document.createElement("ul");
  for (const feature of data.top_features.slice(0, 5)) {
    const item = document.createElement("li");
    item.textContent = `${feature.feature}: ${feature.contribution >= 0 ? "+" : ""}${feature.contribution.toFixed(4)} (${contributionLabel(feature.contribution, data.output_scale)})`;
    list.append(item);
  }
  root.append(list);
  if (!data.top_features.length) {
    const empty = document.createElement("p");
    empty.textContent = "No risk factors available.";
    root.append(empty);
  }
}
