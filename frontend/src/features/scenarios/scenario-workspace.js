import { validateRouteRequest } from "../routing/route-planner.js";
import { validateRoads, routeCollection } from "../map/road-map.js";
import { validateDiagnostics } from "../routing/risk-segments.js";
import { normalizeApiBase, joinApiUrl } from "../../api/api-base.js";

const canonicalId = value => typeof value === "string"
  && value.length <= 20
  && /^(?:0|[1-9]\d*|-[1-9]\d*)$/.test(value)
  && BigInt(value) >= -(2n ** 63n) && BigInt(value) < 2n ** 63n;
const uuid = value => typeof value === "string"
  && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value);
const order = (a, b) => BigInt(a.edge_id) < BigInt(b.edge_id) ? -1 : 1;

export function workspaceLink(href, request, scenarioId) {
  if (!uuid(scenarioId)) throw new Error("Invalid scenario UUID.");
  const url = new URL(href);
  const savedRequest = structuredClone(validateRouteRequest(request));
  delete savedRequest.scenario_id;
  url.searchParams.set("scenario_id", scenarioId.toLowerCase());
  url.searchParams.set("request", JSON.stringify(savedRequest));
  return url.href;
}

export function readWorkspaceLink(href) {
  const query = new URL(href).searchParams;
  const scenarioId = query.get("scenario_id");
  if (scenarioId !== null && !uuid(scenarioId)) throw new Error("Invalid saved scenario UUID in URL.");
  const raw = query.get("request");
  return {scenarioId: scenarioId?.toLowerCase() ?? null,
    request: raw === null ? null : structuredClone(validateRouteRequest(JSON.parse(raw)))};
}

export function scenarioOverrides(roads, entries) {
  validateRoads(roads);
  const known = new Set(roads.features.map(f => f.properties.edge_id)), seen = new Set();
  if (!Array.isArray(entries) || entries.length > 500) throw new Error("At most 500 overrides are allowed.");
  return entries.map(entry => {
    if (!canonicalId(entry?.edge_id) || !known.has(entry.edge_id) || seen.has(entry.edge_id)) {
      throw new Error("Unknown or duplicate directed edge ID.");
    }
    seen.add(entry.edge_id);
    if (typeof entry.blocked !== "boolean" || !(entry.risk_override === null
      || (typeof entry.risk_override === "number" && Number.isFinite(entry.risk_override)
        && entry.risk_override >= 0 && entry.risk_override <= 1))) {
      throw new Error("Risk must be finite in [0,1] or inherit; blocked must be boolean.");
    }
    // The proposed HTTP API accepts one action per edge. Block always wins.
    return entry.blocked ? {edge_id: entry.edge_id, blocked: true, risk_override: null}
      : {edge_id: entry.edge_id, blocked: false, risk_override: entry.risk_override};
  }).filter(entry => entry.blocked || entry.risk_override !== null).sort(order);
}

export class ScenarioApiError extends Error {
  constructor(message, status, resultId = null, metadata = {}) {
    super(message); this.status = status; this.resultId = resultId;
    this.requestId = metadata.requestId ?? null;
    this.retryAfter = metadata.retryAfter ?? null;
    this.details = metadata.details ?? {};
  }
}

export function createScenarioWorkspace({apiUrl, fetcher = fetch, onChange = () => {}, diagnostics = false, headers = {}}) {
  const api = normalizeApiBase(apiUrl);
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Content-Type", "application/json");
  if (!requestHeaders.has("Accept")) requestHeaders.set("Accept", "application/json");
  let state = {phase: "idle", request: null, roads: null, baseline: null, comparison: null,
    overrides: [], scenario: null, resultId: null, error: null, unreachable: false, diagnostics: null};
  let generation = 0, active = null, disposed = false;
  const emit = () => { if (!disposed) onChange(state); };
  function begin(phase) {
    if (disposed) throw new Error("Scenario workspace is closed.");
    active?.abort(); active = new AbortController(); generation++;
    state = {...state, phase, error: null}; emit();
    return {generation, signal: active.signal};
  }
  const current = token => !disposed && token.generation === generation;
  async function call(path, token, body) {
    const response = await fetcher(joinApiUrl(api, path), {method: body === undefined ? "GET" : "POST",
      cache: "no-store", signal: token.signal, headers: new Headers(requestHeaders),
      ...(body === undefined ? {} : {body: JSON.stringify(body)})});
    const payload = await response.json();
    const resultId = response.headers?.get("X-Scenario-Result-ID") ?? null;
    if (resultId !== null && !uuid(resultId)) throw new Error("Invalid scenario result identity.");
    if (!response.ok) {
      throw new ScenarioApiError(payload.error?.message ?? payload.detail ?? `HTTP ${response.status}`, response.status, resultId, {
        requestId: response.headers?.get("X-Request-ID") ?? payload.error?.request_id,
        retryAfter: response.headers?.get("Retry-After"), details: payload.error?.details,
      });
    }
    return {payload, resultId};
  }
  function failed(token, error) {
    if (!current(token)) return;
    state = {...state, phase: "error", comparison: null, diagnostics: null, resultId: error.resultId ?? null,
      unreachable: error.status === 404 && error.resultId !== null && error.resultId !== undefined,
      error: error.status === 404 && !error.resultId && !state.scenario
        ? `${error.message}. Scenario API may not be installed; no scenario route was calculated.` : error.message};
    emit();
  }
  function invalidate() {
    active?.abort(); generation++;
    state = {...state, phase: "ready", scenario: null, comparison: null, diagnostics: null, resultId: null,
      unreachable: false, error: null};
  }
  const graphMatches = payload => payload?.data_pack === state.request.data_pack
    && payload.graph_version === state.roads.graph_version
    && Number.isSafeInteger(payload.network_release_id) && payload.network_release_id > 0;
  function validateComparison(comparison, snapshot) {
    routeCollection(comparison, snapshot.graph_version);
    const known = new Set(snapshot.features.map(f => f.properties.edge_id));
    for (const variant of [comparison.shortest, comparison.safest]) {
      if (variant?.edge_ids?.some(id => !known.has(id))) throw new Error("Route contains an edge outside the loaded snapshot.");
    }
  }
  async function resolve(token, entries) {
    const {payload} = await call("/scenarios/resolve-edges", token, {data_pack: state.request.data_pack,
      graph_version: state.roads.graph_version, edge_ids: entries.map(e => e.edge_id)});
    if (!current(token)) return null;
    if (!graphMatches(payload) || !Array.isArray(payload.edge_ids)
      || payload.edge_ids.length !== entries.length
      || new Set(payload.edge_ids).size !== entries.length
      || entries.some(e => !payload.edge_ids.includes(e.edge_id))) throw new Error("Selection snapshot/IDs changed.");
    return payload;
  }
  function validateRecord(record, identity, entries = null) {
    if (!uuid(record?.id) || !graphMatches(record)
      || record.network_release_id !== identity.network_release_id) throw new Error("Scenario snapshot does not match loaded roads.");
    const normalized = scenarioOverrides(state.roads, record.overrides);
    if (!normalized.length || (entries && JSON.stringify(normalized) !== JSON.stringify(entries))) {
      throw new Error("Saved scenario overrides differ from the requested draft.");
    }
    return {...record, overrides: normalized};
  }
  return {
    getState: () => structuredClone(state),
    async load(request) {
      const baselineRequest = structuredClone(validateRouteRequest(request));
      delete baselineRequest.scenario_id;
      const token = begin("loading");
      state = {...state, request: baselineRequest, roads: null, baseline: null,
        comparison: null, diagnostics: null, overrides: [], scenario: null, resultId: null, unreachable: false}; emit();
      try {
        const {payload: roads} = await call(`/roads?${new URLSearchParams({data_pack: baselineRequest.data_pack})}`, token);
        if (!current(token)) return;
        state = {...state, roads: validateRoads(roads)}; emit();
        const {payload} = await call(diagnostics ? "/routes/compare-diagnostics" : "/routes/compare", token, baselineRequest);
        if (!current(token)) return;
        const envelope = diagnostics ? validateDiagnostics(payload, roads, baselineRequest) : null;
        const baseline = diagnostics ? envelope.baseline.comparison : payload;
        if (!baseline) throw new Error("Baseline route is unreachable.");
        validateComparison(baseline, roads);
        const pinned = structuredClone(baselineRequest);
        if (pinned.risk_context) pinned.risk_context.model_version = baseline.risk_version;
        state = {...state, request: pinned, phase: "ready", baseline, diagnostics: envelope}; emit();
      } catch (error) { failed(token, error); }
    },
    edit(edgeId, blocked, rawRisk) {
      if (!state.roads || !state.baseline) throw new Error("Load a valid baseline first.");
      const risk = rawRisk === null || (typeof rawRisk === "string" && !rawRisk.trim()) ? null : Number(rawRisk);
      if (typeof blocked !== "boolean" || (!blocked && (typeof rawRisk !== "string" && rawRisk !== null))) {
        throw new Error("Use an explicit risk value or inherit.");
      }
      const entry = {edge_id: edgeId, blocked, risk_override: blocked ? null : risk};
      const overrides = scenarioOverrides(state.roads, [...state.overrides.filter(e => e.edge_id !== edgeId), entry]);
      if (overrides.some(e => e.risk_override !== null)
        && (state.request.data_pack !== "dev-mini" || !state.request.risk_context)) {
        throw new Error("Manual risk requires dev-mini with a verified risk_context; other packs support blocks only.");
      }
      invalidate(); state = {...state, overrides}; emit();
    },
    reset() { if (disposed) return; invalidate(); state = {...state, overrides: []}; emit(); },
    invalidateBaseline() {
      if (disposed) return;
      invalidate();
      state = {...state, phase: "idle", baseline: null, roads: null, request: null, overrides: []}; emit();
    },
    async apply(name) {
      if (!state.baseline) throw new Error("Load a valid baseline first.");
      if (typeof name !== "string" || !name.trim() || name.trim().length > 80) throw new Error("Enter a name of 1–80 characters.");
      if (!state.overrides.length) throw new Error("Add an override first; reset restores baseline without saving an empty scenario.");
      const entries = structuredClone(state.overrides), request = structuredClone(state.request);
      const existing = state.scenario;
      const token = begin("saving");
      state = {...state, comparison: null, diagnostics: null, resultId: null, unreachable: false}; emit();
      try {
        const identity = await resolve(token, entries);
        if (!current(token)) return;
        const {payload} = existing && existing.name === name.trim()
          ? {payload: existing} : await call("/scenarios", token, {name: name.trim(), data_pack: identity.data_pack,
            graph_version: identity.graph_version, network_release_id: identity.network_release_id,
            overrides: entries});
        if (!current(token)) return;
        const scenario = validateRecord(payload, identity, entries);
        state = {...state, scenario, phase: "computing"}; emit();
        const calculationRequest = {...request, scenario_id: scenario.id};
        const result = await call(diagnostics ? "/routes/compare-diagnostics" : "/routes/compare", token, calculationRequest);
        if (!current(token)) return;
        let envelope = null;
        if (diagnostics) {
          envelope = validateDiagnostics(result.payload, state.roads, calculationRequest, entries);
          if (!envelope.baseline.comparison) throw new Error("Baseline route is unreachable.");
          state = {...state, baseline: envelope.baseline.comparison};
          if (envelope.scenario.status === "unreachable") {
            state = {...state, phase: "ready", comparison: null, diagnostics: envelope,
              resultId: result.resultId, unreachable: true, error: "Route is unreachable under scenario overrides"};
            emit(); return;
          }
          result.payload = envelope.scenario.comparison;
        }
        validateComparison(result.payload, state.roads);
        if (state.baseline.risk_version !== result.payload.risk_version) throw new Error("Model/risk version changed; reload baseline before comparing.");
        const forbidden = new Set(entries.filter(e => e.blocked).map(e => e.edge_id));
        for (const variant of [result.payload.shortest, result.payload.safest]) {
          if (variant?.edge_ids?.some(id => forbidden.has(id))) throw new Error("Scenario result contains a blocked edge.");
        }
        state = {...state, phase: "ready", comparison: result.payload, diagnostics: envelope, resultId: result.resultId}; emit();
      } catch (error) { failed(token, error); }
    },
    async open(id) {
      if (!state.roads || !state.baseline) throw new Error("Load a valid baseline first.");
      if (!uuid(id)) throw new Error("Enter a scenario UUID.");
      id = id.toLowerCase();
      const token = begin("loading-scenario");
      state = {...state, comparison: null, diagnostics: null, scenario: null, resultId: null, unreachable: false}; emit();
      try {
        const {payload} = await call(`/scenarios/${encodeURIComponent(id)}`, token);
        if (!current(token)) return;
        const entries = scenarioOverrides(state.roads, payload.overrides);
        const identity = await resolve(token, entries);
        if (!current(token)) return;
        const record = validateRecord(payload, identity);
        if (record.overrides.some(e => e.risk_override !== null)
          && (state.request.data_pack !== "dev-mini" || !state.request.risk_context)) {
          throw new Error("Load dev-mini with its verified risk context before opening this manual-risk scenario.");
        }
        if (record.id !== id) throw new Error("Scenario ID changed.");
        state = {...state, phase: "ready", scenario: record, overrides: record.overrides}; emit();
      } catch (error) { failed(token, error); }
    },
    dispose() { disposed = true; generation++; active?.abort(); },
  };
}
