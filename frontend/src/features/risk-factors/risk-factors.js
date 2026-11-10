export function validateExplanation(data) {
  if (!data || !Number.isFinite(data.probability) || data.probability < 0 || data.probability > 1
      || !Number.isFinite(data.base_value) || !["raw", "probability"].includes(data.output_space)
      || !Array.isArray(data.features) || typeof data.model_version !== "string"
      || typeof data.edge_id !== "string") throw new Error("Invalid explanation");
  const names = new Set();
  for (const feature of data.features) {
    if (!feature || typeof feature.name !== "string" || !feature.name.trim()
        || names.has(feature.name) || !Number.isFinite(feature.contribution)) {
      throw new Error("Invalid risk factor");
    }
    names.add(feature.name);
  }
  return { ...data, features: data.features.slice().sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)) };
}

export function renderExplanation(root, payload) {
  const data = validateExplanation(payload);
  root.replaceChildren();
  const summary = document.createElement("p");
  summary.textContent = `Edge ${data.edge_id} · Model ${data.model_version} · Risk ${(data.probability * 100).toFixed(1)}%`;
  root.append(summary);
  const scale = document.createElement("p");
  scale.textContent = `SHAP contributions (${data.output_space}); baseline ${data.base_value}. Contributions explain the model, not causality.`;
  root.append(scale);
  const list = document.createElement("ul");
  for (const feature of data.features.slice(0, 10)) {
    const item = document.createElement("li");
    item.textContent = `${feature.name}: ${feature.contribution >= 0 ? "+" : ""}${feature.contribution.toFixed(4)} (${feature.contribution > 0 ? "increases" : feature.contribution < 0 ? "decreases" : "neutral"} risk)`;
    list.append(item);
  }
  root.append(list);
  if (!data.features.length) {
    const empty = document.createElement("p");
    empty.textContent = "No risk factors available.";
    root.append(empty);
  }
}
