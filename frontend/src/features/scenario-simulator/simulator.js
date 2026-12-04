import { clearRouteDisplay, makeRouteRequest, runRouteComparison, runScenarioSave } from "./scenario-simulator-core.js";
import {normalizeApiBase} from '../../api/api-base.js';

const config = await (await fetch("./map-config.json")).json();
const api = normalizeApiBase(config.apiUrl);
const status = document.querySelector("#status");
const packInput = document.querySelector("#pack");
const selection = document.querySelector("#selection");
const identity = document.querySelector("#identity");
const maplibregl = await import("./maplibre-gl.mjs?v=week11");
const defaults = {
  "dev-mini": ["1", "6"],
  "osm-houston-downtown": ["8719227769", "10038109778"],
  "eu-nl-de-be-2024": ["51.94, 4.435", "50.1284144, 8.5905859"],
};
const centers = {
  "dev-mini": [-95.37, 29.76, 11],
  "osm-houston-downtown": [-95.37, 29.76, 13],
  "eu-nl-de-be-2024": [6.5, 51.1, 6],
};
let roads = null, selected = new Set(), polygon = null, vertices = [], drawing = false;
let scenarioId = null, currentPack = null;
let comparisonRevision = 0;
let selectionRevision = 0, saveRevision = 0;
const map = new maplibregl.Map({
  container: "map", center: [-95.37, 29.76], zoom: 11,
  style: {version: 8, sources: {}, layers: [
    {id: "background", type: "background", paint: {"background-color": "#132733"}},
  ]},
});
map.addControl(new maplibregl.NavigationControl(), "top-right");

async function apiCall(path, options = {}) {
  const response = await fetch(api + path, {
    ...options, headers: {"Content-Type": "application/json", ...options.headers},
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.error?.message ?? body.detail?.message ?? body.detail ?? `HTTP ${response.status}`);
  return {body, response};
}

function routeRequest(scenario = null) {
  return makeRouteRequest(currentPack, document.querySelector("#origin").value,
    document.querySelector("#destination").value, scenario);
}

function updateSelection() {
  selection.textContent = `Выбрано рёбер: ${selected.size}${polygon ? " · полигон готов" : ""}`;
  document.querySelector("#save").disabled = selected.size === 0 && polygon === null;
  document.querySelector("#compare").disabled = !scenarioId;
  if (!scenarioId) identity.textContent = "";
  if (map.getSource("selected") && roads) {
    map.getSource("selected").setData({
      type: "FeatureCollection",
      features: roads.features.filter(f => selected.has(String(f.properties.edge_id))),
    });
  }
}

function showPolygon() {
  const source = map.getSource("selection-polygon");
  if (!source) return;
  const points = polygon?.coordinates[0] ?? vertices;
  source.setData(points.length >= 2 ? {
    type: "Feature", properties: {},
    geometry: {type: "LineString", coordinates: points},
  } : {type: "FeatureCollection", features: []});
}

function clearSelection() {
  comparisonRevision++;
  selectionRevision++;
  selected = new Set(); polygon = null; vertices = []; drawing = false; scenarioId = null;
  document.querySelector("#draw").disabled = false;
  document.querySelector("#finish").disabled = true;
  identity.textContent = "";
  clearRouteDisplay("scenario", map, document);
  showPolygon();
  updateSelection();
}

async function loadPack(pack) {
  currentPack = pack; clearSelection(); status.textContent = "Загрузка дорог…";
  roads = null;
  map.getSource("roads").setData({type: "FeatureCollection", features: []});
  for (const target of ["baseline", "scenario"]) {
    map.getSource(target).setData({type: "FeatureCollection", features: []});
    document.querySelector(`#${target}`).textContent = "—";
  }
  const [origin, destination] = defaults[pack] ?? ["", ""];
  document.querySelector("#origin").value = origin;
  document.querySelector("#destination").value = destination;
  const {body} = await apiCall(`/roads?data_pack=${encodeURIComponent(pack)}`);
  if (currentPack !== pack) return;
  roads = body;
  map.getSource("roads").setData(body);
  const [lon, lat, zoom] = centers[pack] ?? [-95.37, 29.76, 10];
  map.jumpTo({center: [lon, lat], zoom});
  updateSelection();
  status.textContent = `Граф ${body.graph_version}. Нажмите на дорогу или нарисуйте полигон.`;
}

function showRoute(target, result) {
  document.querySelector(target).textContent = result.shortest.status === "ok"
    ? `${(result.shortest.distance_m / 1000).toFixed(2)} км · ${result.shortest.edge_ids.length} рёбер`
    : result.shortest.reason;
  const source = map.getSource(target.slice(1));
  if (source) source.setData(result.shortest.geometry ?? {type: "FeatureCollection", features: []});
}

map.on("load", async () => {
  for (const source of ["roads", "selected", "baseline", "scenario", "selection-polygon"]) {
    map.addSource(source, {type: "geojson", data: {type: "FeatureCollection", features: []}});
  }
  map.addLayer({id: "roads", type: "line", source: "roads", paint: {"line-color": "#7794a7", "line-width": 2}});
  map.addLayer({id: "selected", type: "line", source: "selected", paint: {"line-color": "#ff8d67", "line-width": 5}});
  map.addLayer({id: "selection-polygon", type: "line", source: "selection-polygon", paint: {"line-color": "#ff8d67", "line-width": 3, "line-dasharray": [2, 2]}});
  map.addLayer({id: "baseline", type: "line", source: "baseline", paint: {"line-color": "#53e1b9", "line-width": 4}});
  map.addLayer({id: "scenario", type: "line", source: "scenario", paint: {"line-color": "#f4b860", "line-width": 4}});
  map.on("click", event => {
    if (drawing) {
      vertices.push([event.lngLat.lng, event.lngLat.lat]);
      showPolygon();
      status.textContent = `Точек полигона: ${vertices.length}. Нужно минимум три.`;
      return;
    }
    const features = map.queryRenderedFeatures(event.point, {layers: ["roads"]});
    if (features.length) {
      comparisonRevision++;
      selectionRevision++;
      selected.add(String(features[0].properties.edge_id));
      scenarioId = null;
      clearRouteDisplay("scenario", map, document);
      updateSelection();
    }
  });
  try {
    const {body} = await apiCall("/data-packs");
    for (const item of body.filter(row => row.status === "ready" && defaults[row.id])) {
      packInput.add(new Option(item.name, item.id));
    }
    if (!packInput.options.length) throw new Error("Нет готовых дорожных графов");
    packInput.value = packInput.options[0].value;
    await loadPack(packInput.value);
  } catch (error) { status.textContent = error.message; }
});

packInput.addEventListener("change", () => loadPack(packInput.value).catch(e => status.textContent = e.message));
for (const side of ["origin", "destination"]) {
  document.querySelector(`#${side}`).addEventListener("input", () => {
    comparisonRevision++;
    clearRouteDisplay("baseline", map, document);
    clearRouteDisplay("scenario", map, document);
  });
}
document.querySelector("#draw").addEventListener("click", () => {
  clearSelection(); drawing = true;
  document.querySelector("#draw").disabled = true;
  document.querySelector("#finish").disabled = false;
  status.textContent = "Щёлкните минимум три точки полигона на карте.";
});
document.querySelector("#finish").addEventListener("click", () => {
  if (vertices.length < 3) { status.textContent = "Нужно минимум три точки."; return; }
  polygon = {type: "Polygon", coordinates: [[...vertices, vertices[0]]]};
  selectionRevision++;
  showPolygon();
  drawing = false;
  document.querySelector("#draw").disabled = false;
  document.querySelector("#finish").disabled = true;
  updateSelection();
});
document.querySelector("#clear").addEventListener("click", clearSelection);
document.querySelector("#save").addEventListener("click", async () => {
  const revision = selectionRevision;
  const saveAttempt = ++saveRevision;
  const isCurrent = () => revision === selectionRevision && saveAttempt === saveRevision;
  try {
    const selectionRequest = {
      data_pack: currentPack,
      graph_version: roads.graph_version,
      edge_ids: [...selected],
      polygon: polygon ? structuredClone(polygon) : null,
    };
    const name = document.querySelector("#name").value;
    status.textContent = "Проверка выбора…";
    await runScenarioSave(
      request => apiCall("/scenarios/resolve-edges", {method: "POST", body: JSON.stringify(request)}).then(({body}) => body),
      request => apiCall("/scenarios", {method: "POST", body: JSON.stringify(request)}).then(({body}) => body),
      selectionRequest, name, isCurrent,
      (resolved, saved) => {
        comparisonRevision++;
        clearRouteDisplay("scenario", map, document);
        selected = new Set(resolved.edge_ids);
        scenarioId = saved.id;
        identity.textContent = `Сценарий ${saved.id}`;
        status.textContent = `Сохранено ${resolved.edge_ids.length} блокировок.`;
        updateSelection();
      },
    );
  } catch (error) {
    if (isCurrent()) status.textContent = error.message;
  }
});
document.querySelector("#compare").addEventListener("click", async () => {
  const revision = ++comparisonRevision;
  try {
    const baselineRequest = routeRequest();
    const scenarioRequest = routeRequest(scenarioId);
    const isCurrent = () => revision === comparisonRevision;
    status.textContent = "Расчёт маршрутов…";
    await runRouteComparison(
      request => apiCall("/routes/compare", {method: "POST", body: JSON.stringify(request)}),
      baselineRequest, scenarioRequest, isCurrent,
      ({body}) => showRoute("#baseline", body),
      ({body, response}) => {
        showRoute("#scenario", body);
        identity.textContent = `Сценарий ${scenarioRequest.scenario_id} · результат ${response.headers.get("X-Scenario-Result-ID")}`;
        status.textContent = "Сравнение готово. Базовый граф не изменён.";
      },
      () => {
        clearRouteDisplay("baseline", map, document);
        clearRouteDisplay("scenario", map, document);
      },
    );
  } catch (error) {
    if (revision !== comparisonRevision) return;
    clearRouteDisplay("scenario", map, document);
    document.querySelector("#scenario").textContent = error.message;
    status.textContent = error.message;
  }
});
