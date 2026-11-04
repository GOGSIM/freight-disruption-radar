import { validateRiskLambda, validateRiskRouteRequest } from "../routing/route-planner.js";

// Week 8 is a draft editor, not a scenario API or an alternative router.
export function validateScenarioConfig(config) {
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    throw new TypeError("Scenario configuration must be an object");
  }
  validateRiskRouteRequest(config.request);
  if (config.request.scenario_id != null) {
    throw new TypeError("Scenario drafts require a baseline request without scenario_id");
  }
  const request = structuredClone(config.request);
  request.risk_context.risk_lambda ??= 2;
  return { request };
}

export function validateScenarioDraft(name, rawLambda) {
  if (typeof name !== "string" || !name.trim() || name.trim().length > 80) {
    throw new TypeError("Enter a scenario name of 1–80 characters");
  }
  if (typeof rawLambda !== "string" || !rawLambda.trim()) {
    throw new TypeError("Enter an explicit risk lambda; zero is allowed");
  }
  return { name: name.trim(), risk_lambda: validateRiskLambda(Number(rawLambda)) };
}

export function mountScenarios(root, fetcher = fetch) {
  const field = (id) => root.querySelector(`#${id}`);
  const form = field("scenario-form"), name = field("scenario-name"), lambda = field("scenario-lambda");
  const save = field("scenario-save"), reset = field("scenario-reset"), reloadButton = field("scenario-reload");
  const status = field("scenario-status"), summary = field("scenario-summary");
  let baseline = null, draft = null, generation = 0, active = null, disposed = false;

  function report(state, message) {
    status.dataset.state = state;
    status.textContent = message;
  }
  function enable(enabled) {
    for (const element of [name, lambda, save, reset]) element.disabled = !enabled;
  }
  function clearProvenance() {
    for (const id of ["scenario-data-pack", "scenario-hazard-id", "scenario-impact-version", "scenario-model-version", "scenario-baseline-lambda"]) {
      field(id).textContent = "—";
    }
  }
  function resetDraft() {
    if (!baseline || disposed) return;
    draft = null;
    name.value = "";
    lambda.value = String(baseline.risk_context.risk_lambda);
    summary.textContent = "No draft saved. Baseline request is unchanged.";
    report("ready", "Baseline context loaded. Scenario simulation is unavailable; no route has been calculated.");
  }
  function saveDraft(event) {
    event?.preventDefault();
    if (!baseline || disposed) return;
    try {
      draft = validateScenarioDraft(name.value, lambda.value);
      summary.textContent = `Draft “${draft.name}” · risk lambda ${draft.risk_lambda}. Not applied; kept in memory only.`;
      report("draft", "Draft saved locally in memory. It has not changed the baseline or calculated a scenario route.");
    } catch (error) {
      draft = null;
      summary.textContent = "No valid draft saved. Baseline request is unchanged.";
      report("error", error.message);
    }
  }
  async function reload() {
    if (disposed) return;
    const current = ++generation;
    active?.abort();
    active = new AbortController();
    baseline = null; draft = null;
    enable(false); clearProvenance();
    name.value = ""; lambda.value = ""; summary.textContent = "No draft saved.";
    report("loading", "Loading baseline context…");
    form.setAttribute("aria-busy", "true");
    try {
      const response = await fetcher("./scenarios-config.json", { method: "GET", cache: "no-store", signal: active.signal });
      if (!response.ok) throw new Error(`Scenario configuration unavailable (HTTP ${response.status})`);
      const config = validateScenarioConfig(await response.json());
      if (disposed || current !== generation) return;
      baseline = config.request;
      field("scenario-data-pack").textContent = baseline.data_pack;
      field("scenario-hazard-id").textContent = baseline.risk_context.hazard_id;
      field("scenario-impact-version").textContent = baseline.risk_context.impact_version;
      field("scenario-model-version").textContent = baseline.risk_context.model_version ?? "Selected by backend; not loaded";
      field("scenario-baseline-lambda").textContent = String(baseline.risk_context.risk_lambda);
      enable(true); resetDraft();
    } catch (error) {
      if (!disposed && current === generation) report("error", `${error.message}. Retry loading configuration.`);
    } finally {
      if (!disposed && current === generation) form.setAttribute("aria-busy", "false");
    }
  }
  form.addEventListener("submit", saveDraft);
  reset.addEventListener("click", resetDraft);
  reloadButton.addEventListener("click", reload);
  return { reload, saveDraft, reset: resetDraft,
    getDraft: () => draft ? { ...draft } : null,
    dispose() { disposed = true; generation++; active?.abort(); enable(false); } };
}

if (typeof document !== "undefined" && document.querySelector("#scenario-form")) {
  const controller = mountScenarios(document);
  const onPageHide = (event) => {
    // A cached document resumes with this controller; modules are not rerun.
    if (event.persisted) return;
    controller.dispose();
    window.removeEventListener("pagehide", onPageHide);
  };
  // Do not use once: a cached visit must not consume the final-exit cleanup.
  window.addEventListener("pagehide", onPageHide);
  controller.reload();
}
