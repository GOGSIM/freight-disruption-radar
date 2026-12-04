import {createStore, initialState, changePack, changeEndpoint, swapEndpoints, invalidateRoute, blankEndpoint, blankRoute, blankScenario, blankAnalytics} from "./state.js";
import {routeRequest, identityHeaders, validateResolution, isUuid, isId, canRequestRouting} from "./contracts.js";
import {readLocation, endpointsFromRequest} from "./navigation.js";
import {createScenarioWorkspace, scenarioOverrides} from "../../features/scenarios/scenario-workspace.js";
import {routeCollection} from "../../features/map/road-map.js";
import {validateRouteRequest} from "../../features/routing/route-planner.js";
import {createDrafts, draftIdentity, hasDirtyDraft} from "./drafts.js";
import {searchErrorMessage} from "./ui-messages.js";

const canonical = value => JSON.stringify(value, function(_key, item) {
  return item && typeof item === "object" && !Array.isArray(item) ? Object.fromEntries(Object.entries(item).sort(([a],[b])=>a.localeCompare(b))) : item;
});

export function createController({api, store = createStore(), onNavigate = () => {}, confirmDiscard = () => true, diagnostics = false}) {
  let disposed = false, packEpoch = 0, routeEpoch = 0, restoreEpoch = 0, activePack, activeRoute, activeRestore;
  let workspace = null, workspaceState = null, muted = false;
  let polygonEpoch = 0, activePolygon;
  let navigationEpoch = 0;
  const drafts = createDrafts();
  let pendingDraftRecovery = null;
  const endpointDraft = state => canonical(Object.fromEntries(["origin", "destination"].map(side => {
    const {mode, text, lat, lon, selected} = state.endpoints[side]; return [side, {mode, text, lat, lon, selected}];
  })));
  const draftAnchor = state => ({pack: state.pack, generation: state.generation, endpoints: endpointDraft(state), scenario: state.scenario});
  const unchangedDraft = anchor => {const state = store.get(); return state.pack === anchor.pack && state.generation === anchor.generation
    && endpointDraft(state) === anchor.endpoints && state.scenario === anchor.scenario;};
  function pendingRecovery() {
    if (pendingDraftRecovery && !unchangedDraft(pendingDraftRecovery.anchor)) pendingDraftRecovery = null;
    return pendingDraftRecovery;
  }
  function saveDraft() {
    // A failed entry still has a placeholder, not an authored empty draft.
    // Explicit edits/clear replace its anchor and make the live state authoritative.
    if (!pendingRecovery()) drafts.save(store.get());
  }
  const searches = {origin: {epoch: 0}, destination: {epoch: 0}};
  const live = (pack, epoch) => !disposed && store.get().pack === pack && packEpoch === epoch;
  const navigate = replace => onNavigate(store.get(), replace);
  function stopPolygon() {polygonEpoch++; activePolygon?.abort(); activePolygon = null;}
  function cancelDrawing() {stopPolygon(); store.update(s => ({...s, map: {...s.map, pick: null, drawing: false, polygon: [], polygonStatus: "idle", polygonError: null}}));}
  function stopRoute() {stopPolygon(); routeEpoch++; activeRoute?.abort(); workspace?.dispose(); workspace = null; workspaceState = null;}
  function stopSearch(side) {searches[side].epoch++; searches[side].active?.abort();}
  function edited() {navigationEpoch++; stopRoute(); activeRestore?.abort(); restoreEpoch++;}
  const updateEndpoint = (side, fields) => {edited(); stopSearch(side); store.update(s => changeEndpoint(s, side, fields)); navigate(true);};

  async function allowTransition(target, reason) {
    const token = ++navigationEpoch;
    if (hasDirtyDraft(store.get())) {
      const accepted = await confirmDiscard({reason, target});
      if (disposed || token !== navigationEpoch) return false;
      if (!accepted) return false;
    }
    return !disposed && token === navigationEpoch;
  }

  function restoreDraft(target = null) {
    const state = store.get(), draft = drafts.read(state);
    if (!draft || target?.scenarioId) return;
    const endpoints = Object.fromEntries(["origin", "destination"].map(side => [side,
      {...blankEndpoint(), ...draft.endpoints[side], status: draft.endpoints[side].selected ? "selected" : "idle"}]));
    const restored = {...state, endpoints, useRisk: state.pack === "dev-mini" && draft.useRisk && !["unavailable", "unsupported"].includes(state.capabilities.capabilities.ml.state),
      lambda: draft.lambda, riskContext: draft.riskContext};
    // Explicit shared links win over a different page-local draft.
    if (target?.request) {
      try {if (canonical(routeRequest(restored)) !== canonical(target.request)) return;} catch {return;}
    }
    try {scenarioOverrides(state.roads, draft.overrides);} catch {return;}
    store.update({...restored, route: blankRoute(), restoration: null,
      scenario: {...blankScenario(), name: draft.name, overrides: draft.overrides, draft: true, status: "draft", draftUseRisk: draft.useRisk},
      notice: "Черновик территории восстановлен. Нажмите «Построить», чтобы получить новый базовый маршрут; изменения пока локальные."});
  }

  async function loadPack({restoreDraft: recover = false, target = null} = {}) {
    const start = store.get(), pack = start.pack, epoch = ++packEpoch;
    const pending = pendingRecovery();
    const recovery = recover || pending ? {anchor: draftAnchor(start), target: target ?? pending?.target ?? null} : null;
    if (recovery) pendingDraftRecovery = recovery;
    activePack?.abort(); activePack = new AbortController();
    store.update({capabilityStatus: "loading", capabilityError: null, roadsProgress: null});
    try {
      const caps = await api.capabilities(pack, activePack.signal);
      if (!live(pack, epoch)) return;
      store.update(s => ({...s, capabilities: caps, capabilityStatus: "ready", useRisk: (s.scenario.draftUseRisk ?? s.useRisk) && !["unsupported", "unavailable"].includes(caps.capabilities.ml.state),
        ...(s.scenario.draftIdentity && s.scenario.draftIdentity !== draftIdentity({...s, capabilities: caps})
          ? {scenario: blankScenario(), riskContext: initialState(pack).riskContext} : {})}));
      if (canRequestRouting(caps)) {
        const roads = await api.roads(pack, caps, activePack.signal, progress => {if (live(pack, epoch)) store.update({roadsProgress: progress});});
        if (live(pack, epoch)) {
          const current = store.get();
          if (current.scenario.draftIdentity) scenarioOverrides(roads, current.scenario.overrides);
          store.update({roads});
          if (recovery && pendingDraftRecovery === recovery) {
            if (unchangedDraft(recovery.anchor)) restoreDraft(recovery.target);
            pendingDraftRecovery = null;
          }
        }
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
        name: s.scenario?.name ?? state.scenario.name,
        status: s.phase, error}}));
  }

  async function calculate() {
    const before = store.get(), caps = before.capabilities;
    const recovery = pendingRecovery();
    const draft = before.scenario.draft ? {identity: draftIdentity(before), name: before.scenario.name, overrides: before.scenario.overrides} : null;
    let request;
    try {
      request = routeRequest(before);
      if (!canRequestRouting(caps)) throw Error("Маршрутизатор не готов. Повторно загрузите территорию.");
      identityHeaders(caps, Boolean(request.origin));
    } catch (error) {
      edited(); store.update(s => ({...invalidateRoute(s), route: {...blankRoute(), status: "error", error: error.message},
        ...(draft ? {scenario: {...blankScenario(), name: draft.name, overrides: draft.overrides, draft: true}} : {})}));
      if (recovery && pendingDraftRecovery === recovery) pendingDraftRecovery = {...recovery, anchor: draftAnchor(store.get())};
      return;
    }
    edited();
    const token = routeEpoch, pack = before.pack, epoch = packEpoch;
    activeRoute = new AbortController();
    store.update(s => ({...s, route: {...blankRoute(), status: "loading", request}, scenario: blankScenario(), restoration: null, notice: null,
      map: {...s.map, drawing: false, polygon: [], polygonStatus: "idle", polygonError: null}}));
    try {
      const resolution = request.origin ? await api.resolve(request, caps, activeRoute.signal) : null;
      if (!live(pack, epoch) || token !== routeEpoch) return;
      const roads = store.get().roads ?? await api.roads(pack, caps, activeRoute.signal,
        progress => {if (live(pack, epoch) && token === routeEpoch) store.update({roadsProgress: progress});});
      if (!live(pack, epoch) || token !== routeEpoch) return;
      store.update(s => ({...s, roads, route: {...s.route, resolution}}));
      workspace = createScenarioWorkspace({apiUrl: api.url, fetcher: api.workspaceFetcher(pack, caps, roads), onChange: s => workspaceChanged(s, token), diagnostics});
      await workspace.load(request);
      if (!live(pack, epoch) || token !== routeEpoch) return;
      if (draft && workspaceState?.baseline && draft.identity === draftIdentity(store.get())) {
        const entries = scenarioOverrides(roads, draft.overrides);
        const capabilities = store.get().capabilities.capabilities.scenarios;
        if (entries.some(e => e.blocked) && ["unavailable", "unsupported"].includes(capabilities.blocking.state)) throw Error("Блокировки черновика сейчас недоступны.");
        if (entries.some(e => e.risk_override !== null) && (!request.risk_context || ["unavailable", "unsupported"].includes(capabilities.manual_risk.state))) throw Error("Ручной риск черновика требует доступного учебного risk-контекста.");
        muted = true;
        try {for (const entry of entries) workspace.edit(entry.edge_id, entry.blocked, entry.risk_override === null ? null : String(entry.risk_override));}
        finally {muted = false; workspaceChanged(workspaceState, token);}
        store.update(s => ({...s, scenario: {...s.scenario, name: draft.name, draft: false}}));
      } else if (draft && !workspaceState?.baseline) {
        store.update(s => ({...s, scenario: {...s.scenario, name: draft.name, overrides: draft.overrides, draft: true}}));
      }
      navigate(true);
    } catch (error) {
      if (!live(pack, epoch) || token !== routeEpoch) return;
      let resolution = null;
      if (error.details?.resolution && request.origin) {
        try {resolution = validateResolution(error.details.resolution, request, caps, true);} catch { /* Untrusted error details are not displayed as a snap. */ }
      }
      store.update(s => ({...s, route: {...s.route, status: "error", error: error.message, resolution},
        ...(draft ? {scenario: {...s.scenario, name: draft.name, overrides: draft.overrides, draft: true}} : {})}));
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

  async function readSaved(scenarioId, resultId = null, {confirmed = false} = {}) {
    if (!isUuid(scenarioId) || (resultId !== null && !isUuid(resultId))) throw Error("Введите UUID сценария и результата.");
    scenarioId = scenarioId.toLowerCase(); resultId = resultId?.toLowerCase() ?? null;
    if (!confirmed) {
      if (hasDirtyDraft(store.get()) && !await allowTransition({pack: store.get().pack, scenarioId, resultId}, "saved")) return false;
      navigationEpoch++;
      saveDraft();
    }
    stopSearch("origin"); stopSearch("destination");
    stopRoute();
    const pack = store.get().pack, token = ++restoreEpoch;
    activeRestore?.abort(); activeRestore = new AbortController();
    store.update(s => ({...s, route: blankRoute(), scenario: {...blankScenario(), savedId: scenarioId, status: "loading-saved", error: null},
      endpoints: Object.fromEntries(["origin", "destination"].map(side => [side, {...s.endpoints[side], candidates: [], status: s.endpoints[side].selected ? "selected" : "idle", error: null}])),
      map: {...s.map, drawing: false, polygon: [], polygonStatus: "idle", polygonError: null}}));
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

  return {store, loadPack, calculate, readSaved, hasDirtyDraft: () => hasDirtyDraft(store.get()),
    async reload() {
      if (!await allowTransition({pack: store.get().pack}, "reload")) return false;
      const recovery = pendingRecovery();
      saveDraft(); edited(); stopSearch("origin"); stopSearch("destination");
      api.invalidateRoads?.(store.get().pack);
      store.update(s => {
        const empty = blankScenario(), keep = s.scenario.draft || s.scenario.overrides.length || s.scenario.name !== empty.name;
        return {...invalidateRoute(s), capabilities: null, roads: null,
          riskContext: s.route.request?.risk_context ?? s.riskContext,
          scenario: keep ? {...empty, name: s.scenario.name, overrides: s.scenario.overrides,
            draft: true, status: "draft", draftIdentity: s.scenario.draftIdentity ?? draftIdentity(s), draftUseRisk: s.scenario.draftUseRisk ?? s.useRisk} : empty,
          endpoints: Object.fromEntries(["origin", "destination"].map(side => [side, {...s.endpoints[side], candidates: [], status: s.endpoints[side].selected ? "selected" : "idle", error: null}]))};
      });
      // Editable fields stay live during retry; an older cached projection must
      // not replace a rename or endpoint/risk edit made while roads were absent.
      await loadPack({restoreDraft: Boolean(recovery), target: recovery?.target}); return true;
    },
    dismissSearch(side) {stopSearch(side); store.update(s => ({...s, endpoints: {...s.endpoints, [side]: {...s.endpoints[side], candidates: [], status: s.endpoints[side].selected ? "selected" : "idle"}}}));},
    async setPack(pack) {
      if (pack === store.get().pack) {
        navigationEpoch++;
        if (store.get().capabilityStatus === "ready") return true;
        store.update({notice:null,restoration:null}); navigate(false); await loadPack(); return true;
      }
      changePack(store.get(), pack); // Validate before opening a confirmation.
      if (!await allowTransition({pack, view: store.get().view}, "pack")) return false;
      saveDraft();
      edited(); stopSearch("origin"); stopSearch("destination");
      store.update(s => changePack(s, pack)); navigate(false); await loadPack({restoreDraft: true});
      navigate(true); return true;
    },
    setView(view) {
      if (!["route", "scenarios", "analytics"].includes(view)) throw Error("Неизвестная вкладка.");
      navigationEpoch++;
      if (view !== store.get().view) cancelDrawing();
      store.update({view}); navigate(false);
    },
    updateEndpoint,
    clearEndpoint(side) {updateEndpoint(side, {...blankEndpoint(), mode: store.get().endpoints[side].mode});},
    swap() {
      edited(); stopSearch("origin"); stopSearch("destination");
      store.update(swapEndpoints); navigate(true);
    },
    pick(side, point) {if (store.get().view !== "route") return; updateEndpoint(side, {mode: "coordinates", lat: String(point.lat), lon: String(point.lon), text: ""}); store.update(s => ({...s, map: {...s.map, pick: null}}));},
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
        if (!disposed && token === entry.epoch && pack === store.get().pack) store.update(s => ({...s, endpoints: {...s.endpoints, [side]: {...s.endpoints[side], status: "error", error: searchErrorMessage(error)}}}));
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
      if (!workspace || !workspaceState?.baseline || store.get().scenario.draft) throw Error("Сначала постройте актуальный базовый маршрут для черновика.");
      const capabilities = store.get().capabilities.capabilities.scenarios;
      const admission = blocked ? capabilities.blocking : risk !== null && String(risk).trim() ? capabilities.manual_risk : capabilities.write;
      if (["unavailable", "unsupported"].includes(admission.state)) throw Error("Это изменение недоступно в текущем окружении.");
      workspace.edit(edgeId, blocked, risk); navigate(true);
    },
    startDrawing() {stopPolygon(); store.update(s => ({...s, map: {...s.map, drawing: true, polygon: [], pick: null, polygonStatus: "idle", polygonError: null}}));},
    cancelDrawing,
    async polygon(vertices) {
      stopPolygon();
      const token = routeEpoch, state = store.get();
      const selectionToken = polygonEpoch;
      const current = () => !disposed && token === routeEpoch && selectionToken === polygonEpoch;
      try {
        if (!workspaceState?.baseline || state.scenario.draft || !Array.isArray(vertices) || vertices.length < 3) throw Error("Сначала постройте маршрут и выберите не менее трёх вершин.");
        if (vertices.some(p => !Array.isArray(p) || p.length !== 2 || !p.every(Number.isFinite) || Math.abs(p[0]) > 180 || Math.abs(p[1]) > 90)) throw Error("У вершин полигона некорректные координаты.");
        if (["unavailable", "unsupported"].includes(state.capabilities.capabilities.scenarios.blocking.state)) throw Error("Блокировки недоступны для этой территории.");
        const polygon = {type: "Polygon", coordinates: [[...vertices, vertices[0]]]};
        activePolygon = new AbortController();
        store.update(s => ({...s, map: {...s.map, polygonStatus: "loading", polygonError: null}}));
        const {data} = await api.json("/scenarios/resolve-edges", {body: {data_pack: state.pack,
          graph_version: state.capabilities.graph.graph_version, edge_ids: [], polygon}, signal: activePolygon.signal});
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
        store.update(s => ({...s, map: {...s.map, drawing: false, polygon: [], polygonStatus: "idle", polygonError: null}})); navigate(true);
      } catch (error) {
        if (!current()) return;
        store.update(s => ({...s, map: {...s.map, polygonStatus: "error", polygonError: error.message}})); throw error;
      } finally {if (current()) activePolygon = null;}
    },
    resetScenario() {
      navigationEpoch++; cancelDrawing();
      if (workspace) {workspace.reset(); store.update(s => ({...s, scenario: {...s.scenario, draft: false}}));}
      else store.update({scenario: blankScenario(), route: blankRoute()});
      navigate(true);
    },
    async applyScenario(name) {
      if (!workspaceState?.baseline || store.get().scenario.draft) throw Error("Сначала постройте базовый маршрут. Сохранённая история не пересчитывается автоматически.");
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
      const current = store.get();
      let currentRequest = current.route.request ?? current.restoration?.request ?? null;
      if (!currentRequest) {try {currentRequest = routeRequest(current);} catch { /* Incomplete inputs have no executable URL request. */ }}
      if (currentRequest) {currentRequest = {...currentRequest}; delete currentRequest.scenario_id;}
      if (target.pack === current.pack && current.capabilityStatus === "ready"
          && canonical(target.request) === canonical(currentRequest)
          && target.scenarioId === (current.scenario.record?.id ?? current.scenario.savedId)
          && target.resultId === current.route.resultId) {
        navigationEpoch++;
        if (target.view !== current.view) cancelDrawing();
        store.update(s => ({...s, view: target.view, restoration: {...target, request: null},
          analytics: {...(canonical(s.analytics.selection) === canonical(target.analytics) ? s.analytics : blankAnalytics()), selection: target.analytics}}));
        return true;
      }
      if (!await allowTransition(target, "history")) return false;
      saveDraft();
      edited(); stopSearch("origin"); stopSearch("destination");
      const previous = store.get();
      store.update({...initialState(target.pack, target.view),
        generation: previous.generation + 1, map: {...previous.map, pick: null, drawing: false, polygon: [], polygonStatus: "idle", polygonError: null},
        ...(target.request ? {endpoints: endpointsFromRequest(target.request), useRisk: Boolean(target.request.risk_context), riskContext: target.request.risk_context ?? initialState().riskContext, lambda: String(target.request.risk_context?.risk_lambda ?? 2)} : {}),
        restoration: target, analytics: {...initialState().analytics, selection: target.analytics},
        notice: target.request || target.scenarioId ? "Ссылка восстановлена. Нажмите «Построить», чтобы выполнить новый расчёт." : null});
      const loaded = loadPack({restoreDraft: true, target});
      if (target.scenarioId) await readSaved(target.scenarioId, target.resultId, {confirmed: true});
      await loaded;
      return true;
    },
    dispose() {disposed = true; edited(); activePack?.abort(); stopSearch("origin"); stopSearch("destination"); pendingDraftRecovery = null; drafts.clear(); store.dispose();},
  };
}
