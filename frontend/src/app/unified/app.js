import {createApi} from "./api.js";
import {createController} from "./controller.js";
import {PACKS, coordinate, canRequestRouting} from "./contracts.js";
import {locationFor} from "./navigation.js";
import {createMap as defaultMap} from "./map-host.js";
import {mountAnalytics as defaultAnalytics} from "../../features/unified-analytics/analytics-shell-slot.js";
import {demoExample, demoNodes} from "../../features/shared-map/demo-nodes.js";
import {emptyCollection, routeCollection} from "../../features/map/road-map.js";
import {validateDiagnostics, segmentCollection} from "../../features/routing/risk-segments.js";
import {validateRouteRequest} from "../../features/routing/route-planner.js";

const nf = new Intl.NumberFormat("ru-RU", {maximumFractionDigits: 2});
const diagnosticFormat = new Intl.NumberFormat("ru-RU", {maximumSignificantDigits: 12});
const metres = n => n < 1000 ? `${nf.format(n)} м` : `${nf.format(n / 1000)} км`;
const unavailable = state => ["unavailable", "unsupported"].includes(state);
const EMPTY = emptyCollection();
const el = (doc, tag, text, className) => {const n = doc.createElement(tag); if (text !== undefined) n.textContent = text; if (className) n.className = className; return n;};

export async function mountUnified(doc, {fetcher = fetch, createMap = defaultMap, mountAnalytics = defaultAnalytics, measurePerformance = false, window: win = doc.defaultView} = {}) {
  const byId = id => doc.getElementById(`u-${id}`);
  let performanceObserver;
  if (measurePerformance && win.PerformanceObserver?.supportedEntryTypes.includes("longtask")) {
    performanceObserver = new win.PerformanceObserver(list => {
      const previous = Number(byId("app").dataset.maxLongTaskMs ?? 0);
      byId("app").dataset.maxLongTaskMs = String(Math.max(previous, ...list.getEntries().map(entry => entry.duration)));
    });
    performanceObserver.observe({type:"longtask", buffered:true});
  }
  const configResponse = await fetcher(new URL("./app-config.json", doc.baseURI), {cache: "no-store"});
  if (!configResponse.ok) throw Error("Настройки приложения недоступны. Повторите загрузку страницы.");
  const config = await configResponse.json();
  const api = createApi({base: config.apiUrl, origin: win.location.origin, fetcher, geocodingLanguage: config.geocodingLanguage ?? "en"});
  const controller = createController({api, diagnostics: true, onNavigate(state, replace) {
    const href = locationFor(state, win.location.href);
    if (href !== win.location.href) win.history[replace ? "replaceState" : "pushState"]({}, "", href);
  }});
  const store = controller.store, events = new AbortController();
  const listen = (target, name, fn) => target.addEventListener(name, fn, {signal: events.signal});
  const compactMedia = win.matchMedia("(max-width:600px)");
  const compactLayers = () => {if (compactMedia.matches) doc.querySelector(".layer-control").open = false; byId("map-legend").open = !compactMedia.matches;};
  compactLayers(); listen(compactMedia, "change", compactLayers);
  listen(doc, "keydown", event => {
    if (event.key !== "Escape" || byId("about").open) return;
    doc.querySelector(".layer-control").open = false;
    if (compactMedia.matches) byId("map-legend").open = false;
    if (store.get().map.pick || store.get().map.drawing) {const previous = store.get().map; event.preventDefault(); controller.cancelDrawing(); store.update(s => ({...s, map: {...s.map, pick: null}})); showPanel(true); byId(previous.drawing ? "draw" : `${previous.pick}-pick`).focus();}
  });
  const fail = error => store.update({notice: error.message});
  const run = task => Promise.resolve().then(task).catch(fail);
  let adapter, analytics, disposed = false, mapContextKey, fittedPack, fittedRoute, fittedVariant, detailsMode = "about", selectedEdgeId = "";
  const seenResponses = new WeakSet();
  const responseForView = s => s.view === "scenarios" ? s.route.comparison ?? s.route.baseline : s.route.baseline;
  let previousRoads, roadsIndex = new Map(), previousOverrides, mapOverrides, mapOverrideRoads, editedCollection = EMPTY, routeKey, currentCollection = EMPTY, baselineCollection = EMPTY;
  let endpointKey, endpointCollection = EMPTY, connections = EMPTY, polygonKey, selection = EMPTY, coverageKey, coverage = EMPTY;
  const candidateRefs = new Map();
  function value(id, text) {const input = byId(id); if (input.value !== String(text ?? "")) input.value = String(text ?? "");}
  function showPanel(show) {
    byId("app").classList.toggle("panel-collapsed", !show);
    byId("toggle-panel").setAttribute("aria-expanded", String(show));
    byId("toggle-panel").setAttribute("aria-label", show ? "Скрыть рабочую панель" : "Показать рабочую панель");
    byId("toggle-panel").textContent = show ? "«" : "»";
    adapter?.resize();
  }
  function details(title, content) {
    detailsMode = "table"; byId("about").querySelector("h2").textContent = title;
    byId("about-content").replaceChildren(content); byId("about").showModal();
  }
  function about(state) {
    if (detailsMode !== "about" && byId("about").open) return;
    byId("about").querySelector("h2").textContent = "О данных";
    const container = byId("about-content"); container.replaceChildren();
    const notes = state.pack === "dev-mini"
      ? "Демо — 6 узлов и 12 направленных рёбер. Грузы, события и ML-модель учебные. Их результаты не описывают реальную ситуацию в Houston."
      : state.pack === "osm-houston-downtown" ? "Хьюстон — небольшой закреплённый downtown extract OpenStreetMap. Это не сеть всего города. Реальная ML-модель и аналитика для этого extract не приняты."
        : "Европа — закреплённый major-road corridor NL–DE. Направленный переход EU не равен физическому перекрытию всей дороги. ML для EU недоступен. Аналитика Eurostat / GISCO / GDACS требует полного импорта.";
    container.append(el(doc, "p", notes), el(doc, "p", "Расчёт использует Dijkstra/A* существующего C++ router. Геокодер определяет координаты, но не строит маршрут. Исходная координата проверяется по включительному bbox; привязанный узел и сам путь могут выходить за bbox. Автомобильные въезды, грузовые ограничения и время поездки не подтверждены."),
      el(doc, "p", "Прогнозы привязаны к отдельному маршрутному контексту. Выбранная аналитическая DB-выборка не включает ML автоматически. Сохранённый результат читается без нового inference; новый расчёт запускается явно."));
    container.append(el(doc, "p", "Взвешенная оценка риска учитывает длину пройденных рёбер; максимум — наибольшая оценка отдельного ребра. Поиск с риском минимизирует сумму length × (1 + λ × risk), поэтому путь может быть длиннее. Без принятой модели показываются базовые оценки графа. Отдельные SHAP-объяснения недоступны, пока не подтверждена полная идентичность данных и модели."));
    container.append(el(doc, "pre", JSON.stringify({territory: state.pack, capabilities: state.capabilities,
      route: state.route.request, resolution: state.route.resolution, historical_result: state.route.historical,
      analytics: state.analytics.selection ?? state.analytics.data?.release_ids}, null, 2)));
  }
  function endpointMarkup(side, title, letter) {
    const root = byId(side);
    root.innerHTML = `<div class="endpoint-head"><label for="u-${side}-text">${title} · ${letter}</label><select id="u-${side}-mode" aria-label="Способ ввода точки ${letter}"><option value="address">Адрес</option><option value="coordinates">Координаты</option><option value="id">ID узла</option></select></div>
      <div id="u-${side}-address"><div class="input-row"><input id="u-${side}-text" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="u-${side}-candidates" placeholder="Введите адрес"><button type="button" id="u-${side}-search" aria-label="Найти точку ${letter}">Найти</button><button type="button" id="u-${side}-clear" aria-label="Очистить точку ${letter}">×</button></div><ul id="u-${side}-candidates" class="candidate-list" role="listbox" aria-label="Варианты точки ${letter}" hidden></ul></div>
      <div id="u-${side}-coordinates" class="coordinate-row" hidden><label>Широта ${letter}<input id="u-${side}-lat" inputmode="decimal" placeholder="51.9400"></label><label>Долгота ${letter}<input id="u-${side}-lon" inputmode="decimal" placeholder="4.4350"></label></div>
      <div id="u-${side}-ids" hidden><label>ID ${letter} (signed int64)<input id="u-${side}-id" autocomplete="off" placeholder="Строковый ID узла"></label></div>
      <button type="button" id="u-${side}-pick" class="link-button pick-button">Выбрать ${letter} на карте</button><div id="u-${side}-status" class="endpoint-status" role="status" aria-live="polite"></div>`;
    listen(byId(`${side}-mode`), "change", event => controller.updateEndpoint(side, {mode: event.target.value}));
    for (const field of ["text", "lat", "lon", "id"]) listen(byId(`${side}-${field}`), "input", event => controller.updateEndpoint(side, {[field === "id" ? "text" : field]: event.target.value}));
    listen(byId(`${side}-search`), "click", () => run(() => controller.search(side)));
    listen(byId(`${side}-clear`), "click", () => {controller.clearEndpoint(side); byId(`${side}-text`).focus();});
    listen(byId(`${side}-pick`), "click", () => {store.update(s => ({...s, map: {...s.map, pick: side, drawing: false, polygon: []}})); if (win.matchMedia("(max-width:600px)").matches) showPanel(false);});
    listen(byId(`${side}-text`), "keydown", event => {
      if (event.key === "Enter") {event.preventDefault(); void run(() => controller.search(side));}
      if (event.key === "ArrowDown") {const first = byId(`${side}-candidates`).querySelector("button"); if (first) {event.preventDefault(); first.focus();}}
      if (event.key === "Escape") {controller.dismissSearch(side);}
    });
    listen(byId(`${side}-candidates`), "keydown", event => {
      const buttons = [...byId(`${side}-candidates`).querySelectorAll("button")], i = buttons.indexOf(doc.activeElement);
      if (["ArrowDown", "ArrowUp"].includes(event.key)) {event.preventDefault(); buttons[(i + (event.key === "ArrowDown" ? 1 : buttons.length - 1)) % buttons.length]?.focus();}
      if (event.key === "Escape") {controller.dismissSearch(side); byId(`${side}-text`).focus();}
    });
  }
  endpointMarkup("origin", "Откуда", "A"); endpointMarkup("destination", "Куда", "Б");

  function renderEndpoint(state, side) {
    const p = state.endpoints[side]; value(`${side}-mode`, p.mode); value(`${side}-text`, p.text); value(`${side}-id`, p.text); value(`${side}-lat`, p.lat); value(`${side}-lon`, p.lon);
    byId(`${side}-address`).hidden = p.mode !== "address"; byId(`${side}-coordinates`).hidden = p.mode !== "coordinates"; byId(`${side}-ids`).hidden = p.mode !== "id";
    const status = byId(`${side}-status`); status.dataset.state = p.error ? "error" : p.status;
    status.textContent = p.error ?? (p.status === "loading" ? "Поиск адреса…" : p.status === "empty" ? "Адрес не найден. Уточните запрос или введите координаты."
      : p.selected ? `Выбран: ${p.selected.label}. ${p.selected.source.attribution}` : p.mode === "address" ? "Поиск по Enter или кнопке. Выберите один вариант." : p.mode === "coordinates" ? "Порядок: широта, долгота. Проверка привязки перед маршрутом." : "Диагностический режим. Для обеих точек нужны ID того же графа.");
    const list = byId(`${side}-candidates`); list.hidden = !p.candidates.length;
    byId(`${side}-text`).setAttribute("aria-expanded", String(Boolean(p.candidates.length)));
    if (candidateRefs.get(side) !== p.candidates) {
      candidateRefs.set(side, p.candidates); list.replaceChildren();
      for (const c of p.candidates) {
        const li = doc.createElement("li"), button = el(doc, "button", c.label); button.type = "button"; button.setAttribute("role", "option"); button.setAttribute("aria-selected", "false");
        button.append(el(doc, "small", `${c.synthetic ? "Учебный объект · " : ""}${c.source.attribution} · ${c.lat}, ${c.lon}`));
        listen(button, "click", () => {controller.choose(side, c.id); byId(`${side}-text`).focus();}); li.append(button); list.append(li);
      }
    }
    const geo = state.capabilities?.capabilities.geocoding;
    const disabled = !geo || geo.state === "unsupported" || (geo.state === "unavailable" && geo.provider === null) || p.status === "loading";
    byId(`${side}-search`).disabled = disabled;
    if (p.mode === "address" && geo?.state === "unavailable" && geo.provider === null && !p.error && !p.selected) status.textContent = "Поиск адресов выключен для этой территории. Используйте координаты или диагностический ввод ID.";
  }
  function routeCards(target, comparison, selected, label = "") {
    target.replaceChildren();
    if (!comparison) return;
    for (const [key, title] of [["shortest", "Кратчайший"], ["safest", "С учётом риска"]]) {
      const variant = comparison[key], card = el(doc, "button", undefined, "route-card"); card.type = "button";
      card.disabled = !variant || variant.status !== "ok"; card.setAttribute("aria-pressed", String(!card.disabled && key === selected));
      card.append(el(doc, "span", undefined, "radio-dot")); const text = el(doc, "span"); text.append(el(doc, "strong", label + title));
      if (variant?.status === "ok") {text.append(el(doc, "span", metres(variant.distance_m))); const riskLabel = store.get().route.request?.risk_context ? "Учебная оценка риска" : "Базовая оценка графа, не ML"; text.append(el(doc, "small", variant.distance_m === 0 ? "Нулевой маршрут; дорожная геометрия отсутствует." : `${riskLabel}: ${nf.format(variant.weighted_risk)} · максимум ${nf.format(variant.max_edge_risk)}`));}
      else text.append(el(doc, "small", ["risk-aware routing requires risk_context", "risk_context required"].includes(variant?.reason) ? (store.get().pack === "dev-mini" ? "Включите учебный ML-риск в параметрах маршрута." : "ML-модель для этой территории не принята.") : "Недоступен: " + (variant?.reason ?? "Путь не найден")));
      card.append(text); listen(card, "click", () => controller.selectVariant(key)); target.append(card);
    }
  }
  function analyticsLayers(s, graphVersion = s.route.historical?.graph_version ?? s.capabilities?.graph?.graph_version) {
    if (s.view !== "analytics" || s.analytics.status !== "ready" || !graphVersion) return null;
    const snapshot = s.analytics.data;
    const identity = snapshot?.context;
    if (identity && (identity.graph_version !== graphVersion
      || identity.network_release_id !== s.capabilities?.graph?.network_release_id)) return null;
    return snapshot?.layers ?? null;
  }
  function renderLegend(s) {
    const layers = analyticsLayers(s);
    const count = collection => collection?.features?.length ?? 0;
    const visible = name => doc.querySelector(`[data-layer="${name}"]`)?.checked !== false;
    const counts = {route:count(currentCollection), baseline:count(baselineCollection), connections:count(connections),
      closures:s.view === "scenarios" && visible("edits") && s.scenario.overrides.filter(e => e.blocked).length, edits:s.view === "scenarios" && visible("edits") && s.scenario.overrides.filter(e => !e.blocked).length,
      roads:visible("roads") && count(s.roads), demoNodes:s.pack === demoNodes.data_pack && s.capabilities?.graph?.graph_version === demoNodes.graph_version, hazards:visible("hazards") && count(layers?.hazards),
      freight:visible("freight") && count(layers?.freight ?? layers?.zones), affected:visible("affected") && count(layers?.affected),
      load:visible("load") && count(layers?.load), coverage:visible("coverage") && count(coverage)};
    let available = false;
    for (const row of doc.querySelectorAll("[data-legend]")) {row.hidden = !counts[row.dataset.legend]; available ||= !row.hidden;}
    byId("map-legend").hidden = !available;
    byId("road-legend").textContent = s.pack === "dev-mini" ? "Учебная сеть" : "Дорожная сеть";
    byId("hazard-legend").textContent = s.pack === "eu-nl-de-be-2024" ? "Центроиды GDACS" : "Геометрия угроз";
  }
  function renderScenarios(s) {
    const endpointLabel = side => {const p = s.endpoints[side]; return p.selected?.label ?? (p.mode === "id" ? `ID ${p.text || "не задан"}` : p.lat && p.lon ? `${p.lat}, ${p.lon}` : "не выбрана");};
    byId("scenario-context").textContent = `A: ${endpointLabel("origin")}\nБ: ${endpointLabel("destination")}`;
    const caps = s.capabilities?.capabilities.scenarios, canEdit = Boolean(s.route.baseline) && !["loading", "historical"].includes(s.route.status);
    byId("edit-edge").disabled = !canEdit || unavailable(caps?.blocking.state);
    byId("draw").disabled = !canEdit || unavailable(caps?.blocking.state);
    byId("override").disabled = !canEdit || s.pack !== "dev-mini" || !s.route.request?.risk_context || unavailable(caps?.manual_risk.state);
    byId("save").disabled = !canEdit || !s.scenario.overrides.length || unavailable(caps?.write.state);
    byId("reset").disabled = s.route.status === "loading";
    byId("draw").hidden = s.map.drawing; byId("finish-draw").hidden = !s.map.drawing; byId("cancel-draw").hidden = !s.map.drawing;
    byId("draw-status").textContent = s.map.drawing ? `Кликните по карте. Вершин: ${s.map.polygon.length}; нужно минимум 3. Максимум 500 изменений.` : "";
    byId("edit-count").textContent = String(s.scenario.overrides.length);
    if (previousOverrides !== s.scenario.overrides) {
      previousOverrides = s.scenario.overrides; byId("overrides").replaceChildren();
      for (const entry of s.scenario.overrides) {const li = el(doc, "li", `${entry.blocked ? "Перекрытие" : "Риск " + entry.risk_override} · ${entry.edge_id}`), button = el(doc, "button", "Отменить"); button.type = "button"; button.disabled = !canEdit; listen(button, "click", () => run(() => controller.edit(entry.edge_id, false, null))); li.append(button); byId("overrides").append(li);}
    }
    const historical = s.route.historical;
    byId("scenario-status").textContent = s.scenario.error ?? (s.route.unreachable ? "После изменений маршрут недоступен. Сохранённый результат можно открыть по ссылке."
      : historical ? `Сохранённый результат от ${historical.created_at}. Новый расчёт не выполнялся.` : s.scenario.status === "saved" ? "Прочитаны сохранённые изменения. Для нового расчёта нажмите кнопку ниже." : s.route.status === "loading" ? "Выполняется расчёт…" : s.scenario.record ? "Сценарий сохранён. Правки создадут новую копию." : !s.route.baseline ? "Сначала постройте базовый маршрут во вкладке «Маршрут»." : "Изменения пока локальные.");
    byId("scenario-status").dataset.state = s.scenario.error || s.route.unreachable ? "error" : "ready";
    value("scenario-name", s.scenario.name);
    byId("use-saved").hidden = !s.scenario.record || s.scenario.status !== "saved";
    byId("use-saved").disabled = !s.roads || s.capabilities?.capabilities.routing.state !== "ready";
    const id = s.scenario.record?.id ?? s.scenario.savedId;
    byId("share-box").hidden = !id;
    if (id) {const href = locationFor(s, win.location.href); value("share", href); byId("share-link").href = href; value("saved-id", id); value("result-id", s.route.resultId ?? "");}
    byId("scenario-results").replaceChildren();
    if (s.route.baseline) {const heading = el(doc, "h2", "Исходный маршрут"); byId("scenario-results").append(heading); const cards = el(doc, "div", undefined, "route-cards"); routeCards(cards, s.route.baseline, s.route.selected); byId("scenario-results").append(cards);}
    if (s.route.comparison) {byId("scenario-results").append(el(doc, "h2", historical ? "Сохранённый результат" : "После изменений")); const cards = el(doc, "div", undefined, "route-cards"); routeCards(cards, s.route.comparison, s.route.selected); byId("scenario-results").append(cards);}
  }
  function renderMap(s) {
    if (!adapter) return;
    const graphVersion = s.route.historical?.graph_version ?? s.capabilities?.graph?.graph_version ?? null;
    const analyticIdentity = s.view === "analytics" && s.analytics.status === "ready" ? s.analytics.identity : null;
    const context = {pack: s.pack, graphVersion, generation: s.generation, analyticsIdentity: analyticIdentity};
    const key = JSON.stringify(context); if (key !== mapContextKey) {adapter.setContext(context); mapContextKey = key;}
    if (s.roads !== previousRoads) {
      previousRoads = s.roads;
      const features = s.roads?.features ?? [];
      roadsIndex = new Map();
      for (const feature of features) roadsIndex.set(feature.properties.edge_id, feature);
      const edgeList = byId("edge-list");
      edgeList.replaceChildren();
      for (const {properties:{edge_id:id}} of features.slice(0, 100)) {
        const option = doc.createElement("option");
        option.value = id;
        edgeList.append(option);
      }
    }
    const nextRouteKey = [s.route.baseline, s.route.comparison, s.route.selected, s.route.unreachable, s.view, Boolean(s.scenario.overrides.length)];
    if (!routeKey || nextRouteKey.some((x, i) => x !== routeKey[i])) {
      routeKey = nextRouteKey;
      const scenarioDraft = s.view === "scenarios" && (s.scenario.overrides.length || s.route.unreachable);
      const active = s.view === "scenarios" ? s.route.comparison ?? (scenarioDraft ? null : s.route.baseline) : s.route.baseline;
      currentCollection = active ? {...routeCollection(active, graphVersion), features: routeCollection(active, graphVersion).features.filter(f => f.properties.variant === s.route.selected)} : EMPTY;
      const original = s.view === "scenarios" && (s.route.comparison || scenarioDraft), baseline = original ? s.route.baseline : active;
      baselineCollection = baseline ? {...routeCollection(baseline, graphVersion), features: routeCollection(baseline, graphVersion).features.filter(f => original ? f.properties.variant === s.route.selected : f.properties.variant !== s.route.selected)} : EMPTY;
    }
    const nextEndpointKey = JSON.stringify([s.endpoints, s.route.resolution]);
    if (endpointKey !== nextEndpointKey) {
      endpointKey = nextEndpointKey; endpointCollection = {type: "FeatureCollection", features: []}; connections = {type: "FeatureCollection", features: []};
      for (const side of ["origin", "destination"]) {
        const p = s.endpoints[side]; let point;
        try {point = p.selected ? coordinate(p.selected) : p.mode === "coordinates" && p.lat.trim() && p.lon.trim() ? coordinate({lat: Number(p.lat), lon: Number(p.lon)}) : null;} catch {point = null;}
        if (!point) continue;
        endpointCollection.features.push({type: "Feature", properties: {side}, geometry: {type: "Point", coordinates: [point.lon, point.lat]}});
        const snap = s.route.resolution?.[side];
        if (snap?.valid && snap.snap_distance_m > 0) connections.features.push({type: "Feature", properties: {side, snap_distance_m: snap.snap_distance_m}, geometry: {type: "LineString", coordinates: [[point.lon, point.lat], [snap.snapped.lon, snap.snapped.lat]]}});
      }
    }
    const nextPolygonKey = JSON.stringify(s.map.polygon); if (nextPolygonKey !== polygonKey) {polygonKey = nextPolygonKey; selection = {type: "FeatureCollection", features: s.map.polygon.length < 2 ? [] : [{type: "Feature", properties: {}, geometry: {type: "LineString", coordinates: s.map.polygon}}]};}
    const nextCoverage = JSON.stringify(s.capabilities?.coverage?.bbox); if (nextCoverage !== coverageKey) {coverageKey = nextCoverage; const b = s.capabilities?.coverage?.bbox; coverage = b ? {type: "FeatureCollection", features: [{type: "Feature", properties: {name: "Bbox исходных координат"}, geometry: {type: "Polygon", coordinates: [[[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]], [b[0], b[1]]]]}}]} : EMPTY;}
    if (mapOverrides !== s.scenario.overrides || mapOverrideRoads !== s.roads) {
      mapOverrides = s.scenario.overrides; mapOverrideRoads = s.roads;
      editedCollection = {type: "FeatureCollection", features: s.scenario.overrides.map(e => {const f = roadsIndex.get(e.edge_id); return f ? {...f, properties: {...f.properties, ...e}} : null;}).filter(Boolean)};
    }
    const analytical = analyticsLayers(s, graphVersion);
    adapter.updateLayers({context, collections: {roads: s.roads?.graph_version === graphVersion ? s.roads : EMPTY,
      coverage, route: currentCollection, baseline: baselineCollection, edits: s.view === "scenarios" ? editedCollection : EMPTY, endpoints: endpointCollection, connections, selection,
      freight: analytical?.freight ?? EMPTY, zones: analytical?.zones ?? EMPTY, hazards: analytical?.hazards ?? EMPTY, affected: analytical?.affected ?? EMPTY, load: analytical?.load ?? EMPTY}});
    const packIdentity = `${s.pack}:${graphVersion}`;
    if (fittedPack !== packIdentity && s.capabilities?.coverage) {fittedPack = packIdentity; void adapter.ready.then(() => {if (!disposed && fittedPack === packIdentity) adapter.fitCoverage?.(s.capabilities.coverage.bbox);});}
    const response = responseForView(s), unseen = response && !seenResponses.has(response);
    if (s.route.baseline) seenResponses.add(s.route.baseline); if (s.route.comparison) seenResponses.add(s.route.comparison);
    if (response && (unseen || s.route.selected !== fittedVariant)) {fittedRoute = response; fittedVariant = s.route.selected; void adapter.ready.then(() => {if (!disposed && fittedRoute === response && responseForView(store.get()) === response) adapter.fitRoute(response[s.route.selected]?.geometry);});}
  }
  function render(s) {
    for (const button of doc.querySelectorAll("[data-pack]")) button.setAttribute("aria-pressed", String(button.dataset.pack === s.pack));
    for (const button of doc.querySelectorAll("[data-view]")) button.setAttribute("aria-pressed", String(button.dataset.view === s.view));
    for (const view of ["route", "scenarios", "analytics"]) byId(`${view}-view`).hidden = s.view !== view;
    byId("provenance").textContent = PACKS[s.pack].synthetic ? "Демо: синтетические данные" : `${PACKS[s.pack].label}: закреплённые источники`;
    byId("demo-example-box").hidden = s.pack !== "dev-mini";
    byId("map").parentElement.dataset.roadPack = s.pack;
    byId("notice").hidden = !s.notice; byId("notice").textContent = s.notice ?? "";
    for (const side of ["origin", "destination"]) renderEndpoint(s, side);
    byId("use-risk").checked = s.useRisk; byId("use-risk").disabled = s.pack !== "dev-mini" || unavailable(s.capabilities?.capabilities.ml.state); value("lambda", s.lambda);
    byId("risk-note").textContent = s.pack === "dev-mini" ? "Только учебный маршрутный ML-контекст. Базовый риск непрогнозируемых рёбер наследуется; ноль не означает безопасность." : "Для выбранной территории ML-риск недоступен. Кратчайший путь работает независимо.";
    byId("calculate").disabled = s.capabilityStatus !== "ready" || !canRequestRouting(s.capabilities) || s.route.status === "loading";
    byId("calculate").textContent = s.route.status === "loading" ? "Расчёт…" : "Построить маршрут";
    for (const id of ["route-diagnostics", "scenario-diagnostics"]) byId(id).disabled = !s.route.diagnostics || !s.roads;
    byId("fit").disabled = !responseForView(s)?.[s.route.selected]?.geometry;
    byId("route-status").dataset.state = s.route.error ? "error" : s.route.status;
    byId("route-status").textContent = s.route.error ?? (s.route.status === "loading" ? "Проверка координат и расчёт маршрута…" : s.route.status === "historical" ? "Прочитан сохранённый результат. Новый расчёт не выполнялся." : s.route.baseline ? "Маршрут рассчитан по выбранному графу." : s.capabilityError ?? "Выберите точки A и Б.");
    routeCards(byId("route-results"), s.route.baseline, s.route.selected);
    if (s.route.resolution) for (const side of ["origin", "destination"]) {
      const snap = s.route.resolution[side], letter = side === "origin" ? "A" : "Б";
      const reason = {outside_coverage:`Точка ${letter} находится вне границы выбранной территории.`, snap_distance_exceeded:`Точка ${letter} дальше допустимого расстояния от сети (${metres(s.capabilities.endpoint_policy.max_snap_distance_m)}).`}[snap.reason?.code] ?? `Точка ${letter} отклонена.`;
      const rejectedDistance = !snap.valid && snap.reason?.code === "snap_distance_exceeded" && Number.isFinite(snap.snap_distance_m) && snap.snap_distance_m >= 0;
      const nearest = rejectedDistance ? ` Ближайший узел${s.pack === "dev-mini" && /^[1-6]$/.test(snap.physical_node_id) ? " №" + snap.physical_node_id : ""}: ${metres(snap.snap_distance_m)}. Выберите точку ближе к узлу.` : "";
      byId(`${side}-status`).textContent += snap.valid ? ` Привязка: ${metres(snap.snap_distance_m)}; предел ${metres(snap.max_snap_distance_m)}.` : ` ${reason}${nearest}`;
    }
    renderScenarios(s);
    const labels = {routing: "Маршрутизация", geocoding: "Поиск адресов", analytics: "Аналитика", ml: "ML-риск"}; byId("capabilities").replaceChildren();
    for (const [key, title] of Object.entries(labels)) {const c = s.capabilities?.capabilities[key], row = el(doc, "div", undefined, "capability-row"); row.append(el(doc, "strong", title)); row.append(el(doc, "span", !c ? "Не проверено" : c.state === "ready" ? "Готово" : c.reasons.map(r => r.message).join("; "))); byId("capabilities").append(row);}
    if (s.capabilities && !s.capabilities.endpoint_policy) byId("capabilities").append(el(doc, "p", "Привязка координат не настроена. Диагностический ввод ID узлов остаётся доступен.", "hint"));
    byId("map-context").textContent = s.map.pick ? `Выберите точку ${s.map.pick === "origin" ? "A" : "Б"} на карте.` : s.map.drawing ? "Кликните вершины области, затем замкните полигон." : s.pack === "dev-mini" ? "Учебная сеть: 6 узлов. Улицы OSM — ориентир." : s.pack === "osm-houston-downtown" ? "Houston downtown extract. Маршруты только в доступной сети." : "Европа: направленный коридор основных дорог NL–DE. ML-риск недоступен.";
    byId("map-status").textContent = s.map.message; byId("retry-map").hidden = s.map.status !== "warning";
    const analyticalLayers = analyticsLayers(s);
    const layerState = {basemap:["Географическая подложка",config.map?.enabled !== false],roads:[s.pack === "dev-mini" ? "Учебная сеть" : "Дорожная сеть",Boolean(s.roads?.features.length)],
      hazards:["Угрозы / центроиды",Boolean(analyticalLayers?.hazards?.features.length)],edits:["Ручные изменения",s.view === "scenarios" && Boolean(s.scenario.overrides.length)],
      freight:["Грузовые зоны",Boolean((analyticalLayers?.freight ?? analyticalLayers?.zones)?.features.length)],
      affected:["Затронутые дороги",Boolean(analyticalLayers?.affected?.features.length)],load:["Нагрузка по рёбрам",Boolean(analyticalLayers?.load?.features.length)],coverage:["Граница исходных координат",Boolean(s.capabilities?.coverage)]};
    for (const toggle of doc.querySelectorAll("[data-layer]")) {const [label,available]=layerState[toggle.dataset.layer];toggle.disabled=!available;toggle.parentElement.lastChild.textContent=` ${label}${available ? "" : " — нет активных данных"}`;}
    const metrics = byId("map-metrics"); metrics.replaceChildren(); metrics.hidden = s.view !== "analytics" || s.analytics.status !== "ready";
    if (!metrics.hidden && s.analytics.data) {
      const rows = s.analytics.data.metrics.map(({value, unit, label}) => [value === null ? "Нет данных" : `${nf.format(value)}${unit ? " " + unit : ""}`, label]);
      for (const [amount, label] of rows) {const card = el(doc, "div", undefined, "map-metric"); card.append(el(doc, "strong", amount), el(doc, "span", label)); metrics.append(card);}
    }
    if (byId("about").open && detailsMode === "about") about(s);
    try {renderMap(s); renderLegend(s);} catch (error) {byId("map-status").textContent = `Слой отклонён: ${error.message}`;}
  }
  const unsubscribe = store.subscribe(render);
  analytics = mountAnalytics({root: byId("analytics-slot"), store, api, fetcher, onNavigate: () => {const href = locationFor(store.get(), win.location.href); win.history.replaceState({}, "", href);}});
  for (const button of doc.querySelectorAll("[data-pack]")) listen(button, "click", () => run(() => controller.setPack(button.dataset.pack)));
  for (const button of doc.querySelectorAll("[data-view]")) listen(button, "click", () => {
    const startedAt = win.performance.now(), pack = store.get().pack, view = button.dataset.view;
    const cached = Boolean(store.get().roads) && (view !== "analytics" || store.get().analytics.status === "ready");
    controller.setView(view); showPanel(true); byId("panel").scrollTop = 0;
    win.requestAnimationFrame(() => win.requestAnimationFrame(() => {if (!disposed && store.get().pack === pack && store.get().view === view) Object.assign(byId("app").dataset, {viewSwitchMs:String(win.performance.now() - startedAt), viewSwitchCached:String(cached), measuredView:view});}));
  });
  listen(byId("route-form"), "submit", event => {event.preventDefault(); void run(controller.calculate);});
  listen(byId("swap"), "click", controller.swap);
  listen(byId("demo-example"), "click", () => {
    if (store.get().pack !== "dev-mini") return;
    for (const [index, side] of ["origin", "destination"].entries()) {
      const [lon, lat] = demoExample[index].geometry.coordinates;
      controller.updateEndpoint(side, {mode: "coordinates", text: "", lat: String(lat), lon: String(lon)});
    }
    byId("calculate").focus();
  });
  for (const id of ["use-risk", "lambda"]) listen(byId(id), id === "lambda" ? "input" : "change", () => controller.setRisk(byId("use-risk").checked, byId("lambda").value));
  listen(byId("edit-endpoints"), "click", () => controller.setView("route"));
  listen(byId("edit-edge"), "click", () => run(() => controller.edit(byId("edge").value.trim(), byId("blocked").checked, byId("override").value)));
  const syncEdgeEditor = () => {const id=byId("edge").value; if(id === selectedEdgeId) return; selectedEdgeId=id; const entry = store.get().scenario.overrides.find(e => e.edge_id === id); byId("blocked").checked = entry?.blocked ?? true; value("override", entry?.risk_override ?? "");};
  listen(byId("edge"), "input", syncEdgeEditor); listen(byId("edge"), "change", syncEdgeEditor);
  listen(byId("save"), "click", () => run(() => controller.applyScenario(byId("scenario-name").value)));
  listen(byId("scenario-name"), "input", event => store.update(s => ({...s, scenario: {...s.scenario, name: event.target.value}})));
  listen(byId("reset"), "click", () => run(()=>{controller.resetScenario();value("edge","");selectedEdgeId="";byId("blocked").checked=true;value("override","");}));
  listen(byId("open-saved"), "click", () => run(() => controller.readSaved(byId("saved-id").value.trim(), byId("result-id").value.trim() || null)));
  listen(byId("use-saved"), "click", () => run(controller.useSavedEdits));
  listen(byId("reload"), "click", () => run(controller.reload));
  listen(byId("draw"), "click", () => {controller.startDrawing(); if (win.matchMedia("(max-width:600px)").matches) showPanel(false);});
  listen(byId("finish-draw"), "click", () => run(() => controller.polygon(store.get().map.polygon)));
  listen(byId("cancel-draw"), "click", controller.cancelDrawing);
  listen(byId("toggle-panel"), "click", () => showPanel(byId("app").classList.contains("panel-collapsed")));
  listen(byId("fit"), "click", () => {if (win.matchMedia("(max-width:600px)").matches) showPanel(false); const s = store.get(); adapter?.fitRoute(responseForView(s)?.[s.route.selected]?.geometry);});
  listen(byId("fullscreen"), "click", () => run(() => doc.fullscreenElement ? doc.exitFullscreen() : doc.querySelector(".map-area").requestFullscreen()));
  listen(byId("retry-map"), "click", () => adapter?.retryBasemap?.());
  listen(byId("about-open"), "click", () => {detailsMode = "about"; about(store.get()); byId("about").showModal();});
  listen(byId("about-close"), "click", () => byId("about").close());
  function showDiagnostics() {
    const s = store.get();
    const expected = structuredClone(s.route.request);
    expected.scenario_id = s.route.diagnostics.context.scenario_id;
    if (expected.risk_context && !s.route.diagnostics.context.request.risk_context?.model_version) delete expected.risk_context.model_version;
    const envelope = validateDiagnostics(s.route.diagnostics, s.roads, validateRouteRequest(expected), s.scenario.overrides);
    const content = el(doc, "div"); content.append(el(doc, "p", `Граф ${envelope.context.graph_version}. Модель ${envelope.context.model_version}. Lineage: ${envelope.context.lineage_status}. Объяснения SHAP не подтверждены.`));
    const table = el(doc, "table", undefined, "analytics-table"), head = el(doc, "tr");
    for (const label of ["Путь / ребро", "Метры", "База", "Модель", "Ручной", "Итог", "Источник"]) head.append(el(doc, "th", label)); table.append(head);
    for (const scope of ["baseline", "scenario"]) for (const segment of envelope[scope]?.segments?.[s.route.selected] ?? []) {
      const row = el(doc, "tr"), pick = el(doc, "button", `${scope === "baseline" ? "Исходный" : "Сценарий"} ${segment.ordinal + 1}: ${segment.edge_id}`); pick.type = "button";
      listen(pick, "click", () => {const context = {pack:s.pack, graphVersion:s.roads.graph_version, generation:s.generation, analyticsIdentity:s.view === "analytics" ? s.analytics.identity : null}; adapter?.updateLayers({context, collections:{selection:segmentCollection(segment)}}); adapter?.fitRoute(segment.geometry); byId("about").close(); value("edge",segment.edge_id); byId("edge").dispatchEvent(new Event("change"));});
      const cell=el(doc,"td"); cell.append(pick); row.append(cell);
      for (const v of [segment.distance_m, segment.base_risk, segment.model_risk ?? "—", segment.manual_risk ?? "Наследовать", segment.effective_risk, {base:"База",model:"Модель",scenario:"Ручной"}[segment.source]]) row.append(el(doc,"td",typeof v === "number" ? diagnosticFormat.format(v) : v)); table.append(row);
    }
    const scroll=el(doc,"div",undefined,"table-scroll");scroll.append(table);content.append(scroll);details("Диагностика направленных рёбер",content);
  }
  for (const id of ["route-diagnostics", "scenario-diagnostics"]) listen(byId(id),"click",()=>run(showDiagnostics));
  listen(win, "popstate", () => run(() => controller.restore(win.location.href)));
  const restored = controller.restore(win.location.href);
  try {
    adapter = await createMap({container: byId("map"), config: config.map ?? {}, onStatus: status => {if (!disposed) store.update(s => ({...s, map: {...s.map, ...status}}));},
      onPoint(point) {const s = store.get(); if (s.map.drawing) {store.update(v => ({...v, map: {...v.map, polygon: [...v.map.polygon, [point.lon, point.lat]]}})); return true;} if (s.map.pick) {controller.pick(s.map.pick, point); showPanel(true); return true;} return false;},
      onEdge(id) {if (store.get().view === "scenarios") {value("edge", id); byId("edge").dispatchEvent(new Event("change"));}}});
    if (disposed) adapter.dispose(); else {render(store.get()); void adapter.ready.then(() => {if (!disposed) renderMap(store.get());});}
    for (const toggle of doc.querySelectorAll("[data-layer]")) {adapter.setLayerVisibility(toggle.dataset.layer, toggle.checked); listen(toggle, "change", () => {adapter.setLayerVisibility(toggle.dataset.layer, toggle.checked); if (toggle.dataset.layer === "freight") adapter.setLayerVisibility("zones", toggle.checked); renderLegend(store.get());});}
  } catch {store.update(s => ({...s, map: {...s.map, status: "error", message: "Карта WebGL недоступна. Форма, результаты и таблицы продолжают работать."}}));}
  await restored;
  if (store.get().restoration?.about) {detailsMode = "about"; about(store.get()); byId("about").showModal();}
  function dispose() {if (disposed) return; disposed = true; events.abort(); performanceObserver?.disconnect(); unsubscribe(); analytics?.dispose(); controller.dispose(); adapter?.dispose();}
  listen(win, "pagehide", event => {if (!event.persisted) dispose();});
  return {store, controller, dispose};
}
