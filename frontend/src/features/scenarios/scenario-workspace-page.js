import { createScenarioWorkspace, workspaceLink, readWorkspaceLink } from "./scenario-workspace.js";
import { requestForInputs, endpointInput } from "../map/map-route-config.js";
import { routeCollection, collectionBounds, emptyCollection } from "../map/road-map.js";
import { validateRouteRequest } from "../routing/route-planner.js";
import { segmentCollection } from "../routing/risk-segments.js";

const field = id => document.querySelector(`#workspace-${id}`);
let disposed = false, controller = null, map = null, latest = null, roads = null;
const bindings = [];
let diagnosticIdentity = null, selectedSegment = null;
const diagnosticNumber = value => typeof value === "number"
  ? new Intl.NumberFormat(undefined, {maximumFractionDigits: 6}).format(value) : String(value);
const distanceLabel = metres => metres >= 1000
  ? `${new Intl.NumberFormat(undefined, {maximumFractionDigits: 2}).format(metres / 1000)} km`
  : `${new Intl.NumberFormat(undefined, {maximumFractionDigits: 2}).format(metres)} m`;
const phaseMessages = {
  loading: "Loading roads and baseline… Previous results are cleared.",
  saving: "Saving an immutable scenario copy…",
  computing: "Calculating baseline and scenario on the same context…",
  "loading-scenario": "Loading saved scenario edits…",
};
function renderDiagnostics(state) {
  const envelope = state.diagnostics;
  const variant = field("diagnostic-variant").value || "baseline:shortest";
  const identity = envelope ? `${envelope.context.calculation_id}:${variant}` : null;
  if (identity !== diagnosticIdentity) { diagnosticIdentity = identity; selectedSegment = null; }
  field("segments").replaceChildren();
  const [scope, name] = variant.split(":");
  const branch = envelope?.[scope];
  const segments = branch?.segments?.[name] ?? [];
  const c = envelope?.context;
  field("diagnostic-context").textContent = c
    ? `Calculation ${c.calculation_id} · graph ${c.graph_version} · network ${c.network_release_id} · model ${c.model_version} · batch ${c.batch_fingerprint ?? "base-only"}. Lineage: ${c.lineage_status}.`
    : "No current segment diagnostics. Calculate or reload a baseline.";
  field("explanation").textContent = selectedSegment
    ? `Directed edge ${selectedSegment.edge_id}: effective risk ${diagnosticNumber(selectedSegment.effective_risk)} from ${selectedSegment.source}. Model prediction ${diagnosticNumber(selectedSegment.model_risk ?? "absent; base fallback")}. Model explanations are unavailable for this calculation. Manual edits are shown separately.`
    : "Select a segment. Model explanations are unavailable. Model source lineage and calibration have not been verified.";
  for (const segment of segments) {
    const row = document.createElement("tr");
    const cell = document.createElement("td"), button = document.createElement("button");
    button.type = "button"; button.textContent = `${segment.ordinal + 1}: ${segment.edge_id}`;
    button.setAttribute?.("aria-pressed", String(selectedSegment?.ordinal === segment.ordinal));
    button.addEventListener("click", () => {
      selectedSegment = segment; selectEdge(segment.edge_id); renderDiagnostics(latest);
      field("segments").querySelector?.('button[aria-pressed="true"]')?.focus();
    });
    cell.append(button); row.append(cell);
    for (const value of [segment.distance_m, segment.base_risk, segment.model_risk ?? "No prediction",
      segment.manual_risk ?? "Inherit", segment.effective_risk, segment.source, segment.objective_cost]) {
      const td = document.createElement("td"); td.textContent = diagnosticNumber(value); row.append(td);
    }
    field("segments").append(row);
  }
  map?.getSource?.("workspace-selected-segment")?.setData(segmentCollection(selectedSegment));
}
function listen(target, event, fn) { target.addEventListener(event, fn); bindings.push(() => target.removeEventListener(event, fn)); }
function error(message) { field("status").dataset.state = "error"; field("status").textContent = message; }
function clearLink() {
  const url = new URL(window.location.href);
  url.searchParams.delete("scenario_id"); url.searchParams.delete("request");
  window.history.replaceState(null, "", url.href);
}
function saveLink() {
  const state = controller.getState();
  if (state.scenario) window.history.replaceState(null, "", workspaceLink(window.location.href, state.request, state.scenario.id));
}
function reportError(fn) { return async event => { event?.preventDefault(); try { await fn(); } catch (e) { if (!disposed) error(e.message); } }; }
function render(state) {
  latest = state;
  renderDiagnostics(state);
  const ready = !!state.baseline, busy = ["loading", "saving", "computing", "loading-scenario"].includes(state.phase);
  field("baseline").setAttribute("aria-busy", String(busy));
  field("map").setAttribute("aria-busy", String(busy));
  for (const id of ["edge", "blocked", "edit", "reset", "open"]) field(id).disabled = !ready || (busy && id !== "reset");
  field("risk-override").disabled = !ready || busy || state.request?.data_pack !== "dev-mini" || !state.request?.risk_context;
  field("apply").disabled = !ready || busy || !state.overrides.length;
  field("name").disabled = busy;
  field("overrides").textContent = state.overrides.length ? JSON.stringify(state.overrides, null, 2) : "No overrides.";
  field("identity").textContent = state.scenario ? `Scenario ${state.scenario.id} · ${state.scenario.graph_version} · network ${state.scenario.network_release_id}` : "No saved scenario selected. Edits are local until saved.";
  field("result-id").textContent = state.resultId ? `Saved result: ${state.resultId}` : "";
  field("status").dataset.state = state.error ? "error" : state.phase;
  const completeMessage = state.diagnostics
    ? `Scenario calculated. Baseline and scenario share the same ${state.diagnostics.context.batch_fingerprint ? "prediction batch" : "graph snapshot"}.`
    : "Scenario calculated. Baseline is unchanged.";
  field("status").textContent = state.unreachable ? `${state.error}. Baseline remains available. Change the blocks or reset; no scenario geometry is shown.`
    : state.error ?? (busy ? phaseMessages[state.phase] : state.comparison ? completeMessage
      : ready && state.scenario ? "Saved scenario edits loaded. Calculate to compare with this baseline."
      : ready ? `${state.roads.graph_version} · baseline loaded. Edit or load a scenario.` : "Load a baseline.");
  field("results").replaceChildren();
  for (const [name, comparison] of [["Baseline", state.baseline], ["Scenario", state.comparison]]) {
    for (const variant of ["shortest", "safest"]) {
      const result = comparison?.[variant];
      if (!result) continue;
      const row = document.createElement("tr");
      const zero = result.status === "ok" && result.distance_m === 0;
      const label = `${name} ${variant}${zero ? " · zero route" : ""}`;
      const values = result.status === "ok"
        ? [label, distanceLabel(result.distance_m), diagnosticNumber(result.weighted_risk), diagnosticNumber(result.max_edge_risk)]
        : [`${label} · unavailable`, result.reason ?? "Unavailable"];
      for (const value of values) {
        const cell = document.createElement("td"); cell.textContent = value; row.append(cell);
      }
      if (result.status !== "ok") row.children[1].colSpan = 3;
      field("results").append(row);
    }
  }
  // setData starts asynchronous source work, so isStyleLoaded() can become false
  // while our sources remain usable. Gate on source existence after map load.
  if (!map?.getSource?.("workspace-roads")) return;
  if (roads !== state.roads) {
    roads = state.roads;
    selectEdge("");
    map.getSource("workspace-roads").setData(roads ?? emptyCollection());
    field("edge-list").replaceChildren();
    // Large EU graphs use exact ID input/map picking instead of a 160k option DOM.
    for (const feature of (roads?.features ?? []).slice(0, 500)) {
      const option = document.createElement("option"); option.value = feature.properties.edge_id; field("edge-list").append(option);
    }
    const bounds = roads && collectionBounds(roads);
    if (bounds) map.fitBounds(bounds, {padding: 30, maxZoom: 14, duration: 0});
  }
  const changed = new Map(state.overrides.map(e => [e.edge_id, e]));
  map.getSource("workspace-edits").setData({type: "FeatureCollection", features: (roads?.features ?? [])
    .filter(f => changed.has(f.properties.edge_id)).map(f => ({...f, properties: {...f.properties, ...changed.get(f.properties.edge_id)}}))});
  for (const [source, response] of [["workspace-baseline", state.baseline], ["workspace-comparison", state.comparison]]) {
    map.getSource(source).setData(response ? routeCollection(response, roads.graph_version) : emptyCollection());
  }
}
function selectEdge(id) {
  field("edge").value = id;
  const entry = latest?.overrides.find(e => e.edge_id === id);
  field("blocked").checked = entry?.blocked ?? false;
  field("risk-override").value = entry?.risk_override == null ? "" : String(entry.risk_override);
}
function request() {
  const value = requestForInputs(field("pack").value, field("origin").value, field("destination").value);
  if (field("use-risk").checked) {
    if (value.data_pack !== "dev-mini") throw new Error("ML context is supported only for dev-mini.");
    const rawLambda = field("lambda").value.trim();
    if (!rawLambda) throw new Error("Enter an explicit risk lambda; zero is allowed.");
    value.risk_context = {hazard_id: field("hazard").value, impact_version: field("impact").value,
      risk_lambda: Number(rawLambda), ...(field("model").value.trim() ? {model_version: field("model").value.trim()} : {})};
  }
  return validateRouteRequest(value);
}
async function boot() {
  try {
    const response = await fetch("./scenario-workspace-config.json", {cache: "no-store"});
    if (!response.ok) throw new Error(`Configuration unavailable (${response.status}). Reload to retry.`);
    const config = await response.json(); validateRouteRequest(config.request);
    if (disposed) return;
    const presets = {"dev-mini": {origin_node_id: "1", destination_node_id: "6"},
      "osm-houston-downtown": {origin_node_id: "8719227769", destination_node_id: "10038109778"},
      "eu-nl-de-be-2024": {origin: {lat: 51.94, lon: 4.435}, destination: {lat: 50.1284144, lon: 8.5905859}}};
    const restored = readWorkspaceLink(window.location.href);
    const pack = new URL(window.location.href).searchParams.get("data_pack");
    const initial = restored.request ?? (pack && presets[pack] && pack !== config.request.data_pack
      ? {data_pack: pack, ...presets[pack]} : config.request);
    if (![...field("pack").options].some(option => option.value === initial.data_pack)) {
      const option = document.createElement("option"); option.value = option.textContent = initial.data_pack; field("pack").append(option);
    }
    const usePreset = () => {
      const pack = field("pack").value;
      const next = pack === initial.data_pack ? initial : {data_pack: pack, ...presets[pack]};
      field("origin").value = endpointInput(next, "origin"); field("destination").value = endpointInput(next, "destination");
      field("use-risk").checked = false; field("risk").disabled = true;
    };
    field("pack").value = initial.data_pack; usePreset();
    const context = initial.data_pack === "dev-mini" ? initial.risk_context : null;
    field("hazard").value = context?.hazard_id ?? ""; field("impact").value = context?.impact_version ?? "";
    field("model").value = context?.model_version ?? ""; field("lambda").value = String(context?.risk_lambda ?? 2);
    field("use-risk").checked = !!initial.risk_context;
    field("risk").disabled = !field("use-risk").checked;
    controller = createScenarioWorkspace({apiUrl: config.apiUrl, onChange: render, diagnostics: true});
    const maplibre = await import("./maplibre-gl.mjs");
    if (disposed) return;
    map = new maplibre.Map({container: "workspace-map", center: [-95.37, 29.76], zoom: 11,
      style: {version: 8, sources: {}, layers: [{id: "background", type: "background", paint: {"background-color": "#152630"}}]}});
    map.addControl(new maplibre.NavigationControl());
    map.on("load", () => {
      if (disposed) return;
      for (const source of ["workspace-roads", "workspace-edits", "workspace-baseline", "workspace-comparison", "workspace-selected-segment"]) map.addSource(source, {type: "geojson", data: emptyCollection()});
      map.addLayer({id: "workspace-road-lines", type: "line", source: "workspace-roads", paint: {"line-color": "#7998aa", "line-width": 4}});
      for (const [source, shortest, safest] of [["workspace-baseline", "#54ddc6", "#61a9ff"], ["workspace-comparison", "#ffad55", "#dca0ff"]]) {
        map.addLayer({id: `${source}-lines`, type: "line", source,
          paint: {"line-color": ["case", ["==", ["get", "variant"], "shortest"], shortest, safest], "line-width": source === "workspace-baseline" ? 10 : 5}});
      }
      map.addLayer({id: "workspace-risk-lines", type: "line", source: "workspace-edits", filter: ["!=", ["get", "blocked"], true], paint: {"line-color": "#e7bd65", "line-width": 7}});
      map.addLayer({id: "workspace-block-lines", type: "line", source: "workspace-edits", filter: ["==", ["get", "blocked"], true], paint: {"line-color": "#ff807b", "line-width": 7, "line-dasharray": [2, 2]}});
      map.addLayer({id: "workspace-selected-line", type: "line", source: "workspace-selected-segment", paint: {"line-color": "#ffffff", "line-width": 3}});
      map.on("click", "workspace-road-lines", event => {
        if (!event.features?.[0]) return;
        const edgeId = String(event.features[0].properties.edge_id);
        selectEdge(edgeId);
        const [scope, name] = (field("diagnostic-variant").value || "baseline:shortest").split(":");
        selectedSegment = latest?.diagnostics?.[scope]?.segments?.[name]?.find(s => s.edge_id === edgeId) ?? null;
        renderDiagnostics(latest);
      });
      if (latest) render(latest);
    });
    listen(field("baseline"), "submit", reportError(() => controller.load(request())));
    listen(field("diagnostic-variant"), "change", () => renderDiagnostics(latest));
    listen(field("pack"), "change", reportError(() => { clearLink(); usePreset(); return controller.load(request()); }));
    listen(field("use-risk"), "change", () => { clearLink(); field("risk").disabled = !field("use-risk").checked; controller.invalidateBaseline(); });
    for (const id of ["origin", "destination", "hazard", "impact", "model", "lambda"]) {
      listen(field(id), "input", () => { clearLink(); controller.invalidateBaseline(); });
    }
    listen(field("edge"), "change", () => selectEdge(field("edge").value));
    listen(field("edit"), "click", reportError(() => controller.edit(field("edge").value, field("blocked").checked, field("risk-override").value)));
    listen(field("reset"), "click", () => { clearLink(); controller.reset(); selectEdge(field("edge").value); field("edge").focus(); });
    listen(field("apply"), "click", reportError(async () => {
      await controller.apply(field("name").value);
      const saved = controller.getState().scenario;
      if (saved) { field("saved-id").value = saved.id; saveLink(); }
    }));
    listen(field("open"), "click", reportError(async () => {
      await controller.open(field("saved-id").value.trim());
      const saved = controller.getState().scenario;
      if (saved) { field("name").value = saved.name; saveLink(); }
    }));
    field("inputs").disabled = false;
    await controller.load(request());
    if (restored.scenarioId && !disposed && controller.getState().baseline) {
      field("saved-id").value = restored.scenarioId;
      await controller.open(restored.scenarioId);
      const saved = controller.getState().scenario;
      if (saved) { field("name").value = saved.name; await controller.apply(saved.name); }
    }
  } catch (e) { if (!disposed) error(e.message); }
}
function onHide(event) {
  if (event.persisted) return;
  disposed = true; controller?.dispose(); bindings.forEach(remove => remove()); map?.remove();
  window.removeEventListener("pagehide", onHide);
}
window.addEventListener("pagehide", onHide);
boot();
