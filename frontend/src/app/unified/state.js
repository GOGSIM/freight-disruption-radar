import {PACKS, VIEWS} from "./contracts.js";

export const blankEndpoint = () => ({mode: "address", text: "", lat: "", lon: "", selected: null, candidates: [], status: "idle", error: null});
export const blankRoute = () => ({status: "idle", request: null, resolution: null, baseline: null, comparison: null, diagnostics: null, error: null, selected: "shortest", resultId: null, historical: null});
export const blankScenario = () => ({overrides: [], record: null, name: "Перекрытие дороги", status: "idle", error: null, savedId: null, draft: false});
export const blankAnalytics = () => ({status: "idle", data: null, error: null, selection: null, runs: [], options: null});

export function initialState(pack = "dev-mini", view = "route") {
  if (!Object.hasOwn(PACKS, pack) || !VIEWS.includes(view)) throw Error("Неизвестная территория или вкладка.");
  return {pack, view, generation: 0, capabilities: null, capabilityStatus: "idle", capabilityError: null,
    endpoints: {origin: blankEndpoint(), destination: blankEndpoint()}, useRisk: pack === "dev-mini", lambda: "2",
    riskContext: {hazard_id: "dev-mini:noaa:NWS-2026-09-15-HOU-FLOOD", impact_version: "intersects-v1"},
    route: blankRoute(), scenario: blankScenario(), analytics: blankAnalytics(), roads: null, roadsProgress: null,
    map: {pick: null, status: "loading", message: "Загрузка карты…", polygon: [], drawing: false, polygonStatus: "idle", polygonError: null},
    notice: null, restoration: null};
}

// Large immutable GeoJSON objects are shared, not cloned on each keystroke.
// All transitions replace their affected branches; consumers must not mutate them.
export function createStore(value = initialState()) {
  let state = value;
  const listeners = new Set();
  return {get: () => state,
    update(change) {state = typeof change === "function" ? change(state) : {...state, ...change}; for (const fn of [...listeners]) fn(state); return state;},
    subscribe(fn) {listeners.add(fn); fn(state); return () => listeners.delete(fn);},
    dispose() {listeners.clear();}};
}

export function changePack(state, pack) {
  if (!Object.hasOwn(PACKS, pack)) throw Error("Неизвестная территория.");
  if (pack === state.pack) return state;
  return {...initialState(pack, state.view), generation: state.generation + 1,
    map: {...state.map, pick: null, polygon: [], drawing: false, polygonStatus: "idle", polygonError: null}};
}

export function invalidateRoute(state) {
  return {...state, generation: state.generation + 1, route: blankRoute(), scenario: blankScenario(), restoration: null, notice: null,
    map: {...state.map, polygon: [], drawing: false, polygonStatus: "idle", polygonError: null}};
}

export function changeEndpoint(state, side, fields) {
  if (!["origin", "destination"].includes(side)) throw Error("Неизвестная точка.");
  const next = invalidateRoute(state);
  const previous = state.endpoints[side];
  return {...next, endpoints: {...state.endpoints, [side]: {...previous, ...fields,
    selected: null, candidates: [], status: "idle", error: null}}};
}

export function swapEndpoints(state) {
  const next = invalidateRoute(state);
  return {...next, endpoints: {origin: {...state.endpoints.destination, candidates: [], status: "idle", error: null},
    destination: {...state.endpoints.origin, candidates: [], status: "idle", error: null}}};
}
