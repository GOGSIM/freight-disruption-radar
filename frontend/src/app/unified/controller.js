import {createStore, initialState, changePack, changeEndpoint, swapEndpoints, invalidateRoute, blankEndpoint, blankRoute, blankScenario} from "./state.js";
import {routeRequest, identityHeaders, validateResolution, isUuid, isId, canRequestRouting} from "./contracts.js";
import {readLocation, endpointsFromRequest} from "./navigation.js";
import {createScenarioWorkspace, scenarioOverrides} from "../../features/scenarios/scenario-workspace.js";
import {routeCollection} from "../../features/map/road-map.js";
import {validateRouteRequest} from "../../features/routing/route-planner.js";

const canonical = value => JSON.stringify(value, function(_key, item) {
  return item && typeof item === "object" && !Array.isArray(item) ? Object.fromEntries(Object.entries(item).sort(([a],[b])=>a.localeCompare(b))) : item;
});

export function createController({api, store = createStore(), onNavigate = () => {}, diagnostics = false}) {
  let disposed = false, packEpoch = 0, routeEpoch = 0, restoreEpoch = 0, activePack, activeRoute, activeRestore;
  let workspace = null, workspaceState = null, muted = false;
  let polygonEpoch = 0, activePolygon;
  const searches = {origin: {epoch: 0}, destination: {epoch: 0}};
  const live = (pack, epoch) => !disposed && store.get().pack === pack && packEpoch === epoch;
  const navigate = replace => onNavigate(store.get(), replace);
  function stopPolygon() {polygonEpoch++; activePolygon?.abort(); activePolygon = null;}
  function cancelDrawing() {stopPolygon(); store.update(s => ({...s, map: {...s.map, drawing: false, polygon: []}}));}
  function stopRoute() {stopPolygon(); routeEpoch++; activeRoute?.abort(); workspace?.dispose(); workspace = null; workspaceState = null;}
  function stopSearch(side) {searches[side].epoch++; searches[side].active?.abort();}
  function edited() {stopRoute(); activeRestore?.abort(); restoreEpoch++;}
  const updateEndpoint = (side, fields) => {edited(); stopSearch(side); store.update(s => changeEndpoint(s, side, fields)); navigate(true);};

  async function loadPack() {
    const pack = store.get().pack, epoch = ++packEpoch;
    activePack?.abort(); activePack = new AbortController();
    store.update({capabilityStatus: "loading", capabilityError: null});
    try {
      const caps = await api.capabilities(pack, activePack.signal);
      if (!live(pack, epoch)) return;
      store.update(s => ({...s, capabilities: caps, capabilityStatus: "ready", useRisk: s.useRisk && !["unsupported", "unavailable"].includes(caps.capabilities.ml.state)}));
      if (canRequestRouting(caps)) {
        const roads = await api.roads(pack, caps, activePack.signal);
        if (live(pack, epoch)) store.update({roads});
      }
    } catch (error) {
      if (live(pack, epoch)) store.update(s => ({...s, capabilityStatus: s.capabilities ? "ready" : "error", capabilityError: error.message}));
    }
  }

  function workspaceChanged(s, token) {
    if (disposed || token !== routeEpoch) return;
    workspaceState = s;
    if (muted) return;
    const error = s.error && (/unreachable/i.test(s.error) ? "Маршрут между выбранными точками недостижим в этом направлении."
      : s.error.replace(". Scenario API may not be installed; no scenario route was calculated.", ""));
    const status = ["loading", "saving", "computing", "loading-scenario"].includes(s.phase) ? "loading" : s.error ? "error" : s.baseline ? "ready" : "idle";
    store.update(state => ({...state,
      route: {...state.route, status, request: s.request ?? state.route.request, baseline: s.baseline, comparison: s.comparison,
        resultId: s.resultId, diagnostics: s.diagnostics, historical: null, error, unreachable: s.unreachable},
      scenario: {...state.scenario, overrides: s.overrides, record: s.scenario, savedId: s.scenario?.id ?? null,
        status: s.phase, error}}));
  }

  async function calculate() {
    const before = store.get(), caps = before.capabilities;
    let request;
    try {
      request = routeRequest(before);
      if (!canRequestRouting(caps)) throw Error("Маршрутизатор не готов. Повторно загрузите территорию.");
      identityHeaders(caps, Boolean(request.origin));
    } catch (error) {
      edited(); store.update(s => ({...invalidateRoute(s), route: {...blankRoute(), status: "error", error: error.message}})); return;
    }
    edited();
    const token = routeEpoch, pack = before.pack, epoch = packEpoch;
    activeRoute = new AbortController();
    store.update(s => ({...s, route: {...blankRoute(), status: "loading", request}, scenario: blankScenario(), restoration: null, notice: null}));
    try {
      const resolution = request.origin ? await api.resolve(request, caps, activeRoute.signal) : null;
      if (!live(pack, epoch) || token !== routeEpoch) return;
      const roads = store.get().roads ?? await api.roads(pack, caps, activeRoute.signal);
      if (!live(pack, epoch) || token !== routeEpoch) return;
      store.update(s => ({...s, roads, route: {...s.route, resolution}}));
      workspace = createScenarioWorkspace({apiUrl: api.url, fetcher: api.workspaceFetcher(pack, caps, roads), onChange: s => workspaceChanged(s, token), diagnostics});
      await workspace.load(request);
      if (token === routeEpoch) navigate(true);
    } catch (error) {
      if (!live(pack, epoch) || token !== routeEpoch) return;
      let resolution = null;
      if (error.details?.resolution && request.origin) {
        try {resolution = validateResolution(error.details.resolution, request, caps, true);} catch { /* Untrusted error details are not displayed as a snap. */ }
      }
      store.update(s => ({...s, route: {...s.route, status: "error", error: error.message, resolution}}));
    }
  }

  function validateRecord(record, state) {
    const graph = state.capabilities?.graph;
    if (!isUuid(record?.id) || record.data_pack !== state.pack || record.graph_version !== graph?.graph_version
        || !Number.isSafeInteger(record.network_release_id) || String(record.network_release_id) !== graph.network_release_id
        || typeof record.name !== "string" || !record.name.trim() || !state.roads) throw Error("Сценарий относится к другому snapshot или дороги ещё не загружены.");
    scenarioOverrides(state.roads, record.overrides);
    return record;
  }

  async function readSaved(scenarioId, resultId = null) {
    if (!isUuid(scenarioId) || (resultId !== null && !isUuid(resultId))) throw Error("Введите UUID сценария и результата.");
    scenarioId = scenarioId.toLowerCase(); resultId = resultId?.toLowerCase() ?? null;
    stopRoute();
    const pack = store.get().pack, token = ++restoreEpoch;
    activeRestore?.abort(); activeRestore = new AbortController();
    store.update(s => ({...s, route: blankRoute(), scenario: {...blankScenario(), savedId: scenarioId, status: "loading-saved", error: null}}));
    try {
      const {data: record} = await api.json(`/scenarios/${scenarioId}`, {signal: activeRestore.signal});
      if (disposed || token !== restoreEpoch || pack !== store.get().pack) return;
      if (record.id !== scenarioId || record.data_pack !== pack || typeof record.graph_version !== "string" || !record.graph_version.trim()
          || !Number.isSafeInteger(record.network_release_id) || record.network_release_id <= 0 || !Array.isArray(record.overrides)
          || !record.overrides.length || record.overrides.length > 500 || new Set(record.overrides.map(e => e.edge_id)).size !== record.overrides.length
          || record.overrides.some(e => !isId(e.edge_id) || typeof e.blocked !== "boolean" || (e.blocked ? e.risk_override !== null
            : !Number.isFinite(e.risk_override) || e.risk_override < 0 || e.risk_override > 1))
          || typeof record.name !== "string" || !record.name.trim()) throw Error("Сохранённый сценарий не соответствует ссылке.");
      let result = null, savedBaseline = null, savedComparison = null, savedDiagnostics = null;
      if (resultId) {
        result = (await api.json(`/scenarios/${scenarioId}/results/${resultId}`, {signal: activeRestore.signal})).data;
        if (disposed || token !== restoreEpoch || pack !== store.get().pack) return;
        const request = validateRouteRequest(result.request);
        if (result.id !== resultId || result.scenario_id !== scenarioId || result.graph_version !== record.graph_version
            || request.scenario_id !== scenarioId || request.data_pack !== pack || !["ok", "unreachable"].includes(result.status)
            || typeof result.risk_version !== "string" || !result.risk_version.trim()) throw Error("Сохранённый результат не соответствует сценарию.");
        if (result.response?.context) {
          const c = result.response.context, branch = result.response.scenario;
          if (c.data_pack !== pack || c.graph_version !== record.graph_version || c.network_release_id !== record.network_release_id
              || c.scenario_id !== scenarioId || c.model_version !== result.risk_version || !isUuid(c.calculation_id)
              || canonical(c.request) !== canonical(result.request) || branch?.status !== result.status) throw Error("Контекст сохранённой диагностики не соответствует сценарию.");
          savedBaseline = result.response.baseline?.comparison ?? null;
          savedComparison = branch.comparison ?? null; savedDiagnostics = result.response;
          if (savedBaseline) routeCollection(savedBaseline, result.graph_version);
          if ((result.status === "ok") !== Boolean(savedComparison)) throw Error("Состояние сохранённого пути противоречит результату.");
        } else savedComparison = result.status === "ok" ? result.response : null;
        if (savedComparison) {
          routeCollection(savedComparison, result.graph_version);
          if (savedComparison.risk_version !== result.risk_version) throw Error("Версия риска сохранённого результата различается.");
        } else if (!savedDiagnostics && typeof result.response?.reason !== "string") throw Error("Некорректный сохранённый недостижимый результат.");
      }
      // Restoration is GET-only: never call load/apply/inference or resolve-edges.
      store.update(s => ({...s, scenario: {...s.scenario, record, savedId: record.id, overrides: record.overrides, name: record.name, status: "saved", error: null},
        ...(result ? {endpoints: endpointsFromRequest(result.request), useRisk: Boolean(result.request.risk_context), riskContext: result.request.risk_context ?? s.riskContext, lambda: String(result.request.risk_context?.risk_lambda ?? 2),
          route: {...blankRoute(), request: result.request, resultId, historical: result,
            baseline: savedBaseline, comparison: savedComparison, diagnostics: savedDiagnostics, status: "historical", unreachable: result.status === "unreachable"}} : {}),
        notice: "Загружены сохранённые данные. Новый расчёт выполняется только по кнопке."}));
      navigate(true);
    } catch (error) {
      if (!disposed && token === restoreEpoch && pack === store.get().pack) store.update(s => ({...s, scenario: {...s.scenario, status: "error", error: error.message}}));
    }
  }

  return {store, loadPack, calculate, readSaved,
    reload() {edited(); store.update(s => ({...invalidateRoute(s), capabilities: null, roads: null})); return loadPack();},
    dismissSearch(side) {stopSearch(side); store.update(s => ({...s, endpoints: {...s.endpoints, [side]: {...s.endpoints[side], candidates: [], status: s.endpoints[side].selected ? "selected" : "idle"}}}));},
    setPack(pack) {
      if (pack === store.get().pack) {
        if (store.get().capabilityStatus === "ready") return;
        store.update({notice:null,restoration:null}); navigate(false); return loadPack();
      }
      edited(); stopSearch("origin"); stopSearch("destination");
      store.update(s => changePack(s, pack)); navigate(false); return loadPack();
    },
    setView(view) {
      if (!["route", "scenarios", "analytics"].includes(view)) throw Error("Неизвестная вкладка.");
      if (view !== store.get().view) cancelDrawing();
      store.update({view}); navigate(false);
    },
    updateEndpoint,
    clearEndpoint(side) {updateEndpoint(side, blankEndpoint());},
    swap() {
      edited(); stopSearch("origin"); stopSearch("destination");
      store.update(swapEndpoints); navigate(true);
    },
    pick(side, point) {updateEndpoint(side, {mode: "coordinates", lat: String(point.lat), lon: String(point.lon), text: ""}); store.update(s => ({...s, map: {...s.map, pick: null}}));},
    setRisk(useRisk, lambda) {edited(); store.update(s => ({...invalidateRoute(s), useRisk: s.pack === "dev-mini" && useRisk, lambda})); navigate(true);},
    async search(side) {
      const state = store.get(), pack = state.pack, text = state.endpoints[side].text;
      stopSearch(side); const entry = searches[side], token = entry.epoch;
      entry.active = new AbortController();
      store.update(s => ({...s, endpoints: {...s.endpoints, [side]: {...s.endpoints[side], status: "loading", candidates: [], error: null}}}));
      try {
        if (text.trim().length < 3 || text.trim().length > 200) throw Error("Введите от 3 до 200 символов и нажмите поиск.");
        const value = await api.search(pack, text, entry.active.signal);
        if (disposed || token !== entry.epoch || pack !== store.get().pack) return;
        store.update(s => ({...s, endpoints: {...s.endpoints, [side]: {...s.endpoints[side], candidates: value.candidates, status: value.candidates.length ? "results" : "empty", error: null}}}));
      } catch (error) {
        if (!disposed && token === entry.epoch && pack === store.get().pack) store.update(s => ({...s, endpoints: {...s.endpoints, [side]: {...s.endpoints[side], status: "error", error: error.retryAfter ? `${error.message} Повторите через ${error.retryAfter} с.` : error.message}}}));
      }
    },
    choose(side, id) {
      const c = store.get().endpoints[side].candidates.find(c => c.id === id);
      if (!c) throw Error("Выберите вариант из текущего списка.");
      edited(); stopSearch(side);
      store.update(s => ({...invalidateRoute(s), endpoints: {...s.endpoints, [side]: {...s.endpoints[side], selected: c,
        text: c.label, candidates: [], lat: String(c.lat), lon: String(c.lon), status: "selected", error: null}}}));
      navigate(true);
    },
    edit(edgeId, blocked, risk) {
      if (!workspace || !workspaceState?.baseline) throw Error("Сначала постройте актуальный базовый маршрут.");
      const capabilities = store.get().capabilities.capabilities.scenarios;
      const admission = blocked ? capabilities.blocking : risk !== null && String(risk).trim() ? capabilities.manual_risk : capabilities.write;
      if (["unavailable", "unsupported"].includes(admission.state)) throw Error("Это изменение недоступно в текущем окружении.");
      workspace.edit(edgeId, blocked, risk); navigate(true);
    },
    startDrawing() {stopPolygon(); store.update(s => ({...s, map: {...s.map, drawing: true, polygon: [], pick: null}}));},
    cancelDrawing,
    async polygon(vertices) {
      stopPolygon();
      if (!workspaceState?.baseline || vertices.length < 3) throw Error("Сначала постройте маршрут и выберите не менее трёх вершин.");
      const token = routeEpoch, state = store.get();
      const selectionToken = polygonEpoch;
      const current = () => !disposed && token === routeEpoch && selectionToken === polygonEpoch;
      if (["unavailable", "unsupported"].includes(state.capabilities.capabilities.scenarios.blocking.state)) throw Error("Блокировки недоступны для этой территории.");
      const polygon = {type: "Polygon", coordinates: [[...vertices, vertices[0]]]};
      activePolygon = new AbortController();
      let data;
      try {
        ({data} = await api.json("/scenarios/resolve-edges", {body: {data_pack: state.pack,
          graph_version: state.capabilities.graph.graph_version, edge_ids: [], polygon}, signal: activePolygon.signal}));
      } catch (error) {if (!current()) return; throw error;}
      finally {if (current()) activePolygon = null;}
      if (!current()) return;
      if (data.data_pack !== state.pack || data.graph_version !== state.capabilities.graph.graph_version
          || String(data.network_release_id) !== state.capabilities.graph.network_release_id || !Array.isArray(data.edge_ids)
          || data.edge_ids.some(id => !isId(id))) throw Error("Выбор полигоном относится к другому snapshot.");
      if (!data.edge_ids.length) throw Error("Полигон не пересекает доступные дороги.");
      if (new Set(data.edge_ids).size !== data.edge_ids.length) throw Error("В выборе полигоном повторяются ID переходов.");
      if (new Set([...workspaceState.overrides.map(e => e.edge_id), ...data.edge_ids]).size > 500) throw Error("Максимум 500 изменений. Уменьшите полигон.");
      scenarioOverrides(state.roads, data.edge_ids.map(edge_id => ({edge_id, blocked: true, risk_override: null})));
      muted = true;
      try {for (const id of data.edge_ids) workspace.edit(id, true, null);} finally {muted = false; workspaceChanged(workspaceState, token);}
      store.update(s => ({...s, map: {...s.map, drawing: false, polygon: []}})); navigate(true);
    },
    resetScenario() {cancelDrawing(); if (workspace) workspace.reset(); else store.update({scenario: blankScenario(), route: blankRoute()}); navigate(true);},
    async applyScenario(name) {
      if (!workspaceState?.baseline) throw Error("Сначала постройте базовый маршрут. Сохранённая история не пересчитывается автоматически.");
      const caps = store.get().capabilities.capabilities.scenarios;
      if (["unsupported", "unavailable"].includes(caps.write.state)) throw Error("Сохранение сценариев сейчас недоступно.");
      cancelDrawing();
      store.update(s => ({...s, scenario: {...s.scenario, name}}));
      await workspace.apply(name); navigate(true);
    },
    async useSavedEdits() {
      const record = validateRecord(store.get().scenario.record, store.get());
      const expected = routeEpoch + 1;
      await calculate();
      if (routeEpoch === expected && workspaceState?.baseline) await workspace.open(record.id);
      navigate(true);
    },
    selectVariant(selected) {if (!["shortest", "safest"].includes(selected)) return; store.update(s => ({...s, route: {...s.route, selected}}));},
    async restore(href) {
      let target;
      try {target = readLocation(href);} catch (error) {store.update({notice: error.message}); return;}
      edited(); stopSearch("origin"); stopSearch("destination");
      const previous = store.get();
      store.update({...initialState(target.pack, target.view),
        generation: previous.generation + 1, map: {...previous.map, pick: null, drawing: false, polygon: []},
        ...(target.request ? {endpoints: endpointsFromRequest(target.request), useRisk: Boolean(target.request.risk_context), riskContext: target.request.risk_context ?? initialState().riskContext, lambda: String(target.request.risk_context?.risk_lambda ?? 2)} : {}),
        restoration: target, analytics: {...initialState().analytics, selection: target.analytics},
        notice: target.request || target.scenarioId ? "Ссылка восстановлена. Нажмите «Построить», чтобы выполнить новый расчёт." : null});
      const loaded = loadPack();
      if (target.scenarioId) await readSaved(target.scenarioId, target.resultId);
      await loaded;
    },
    dispose() {disposed = true; edited(); activePack?.abort(); stopSearch("origin"); stopSearch("destination"); store.dispose();},
  };
}
