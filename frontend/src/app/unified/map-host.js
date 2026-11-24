import {emptyCollection, collectionBounds} from "../../features/map/road-map.js";

export const LAYER_NAMES = Object.freeze(["coverage", "freight", "zones", "roads", "hazards", "affected", "load", "baseline", "route", "edits", "connections", "selection", "endpoints"]);
const analytical = new Set(["freight", "zones", "hazards", "affected", "load"]);

// Shell-owned default adapter. Participant 1 can supply createMap with this same
// interface to mountUnified; views never own, recreate or remove a map instance.
export async function createMap({container, config = {}, onStatus = () => {}, onPoint = () => {}, onEdge = () => {}, library}) {
  const lib = library ?? await import("../../../maplibre-gl.mjs");
  let context = null, disposed = false, loaded = false, popup;
  const data = new Map(LAYER_NAMES.map(name => [name, emptyCollection()])), visibility = new Map();
  const enabled = config.enabled !== false;
  const style = {version: 8, sources: enabled ? {"w17-basemap": {type: "raster", tiles: [config.tilesUrl ?? "https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
    tileSize: 256, maxzoom: config.maxZoom ?? 19, attribution: config.attribution ?? '<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>'}} : {},
  layers: [{id: "w17-background", type: "background", paint: {"background-color": "#eef1ed"}},
    ...(enabled ? [{id: "w17-basemap", type: "raster", source: "w17-basemap"}] : [])]};
  const map = new lib.Map({container, style, center: [6, 51], zoom: 5, attributionControl: true});
  map.addControl(new lib.NavigationControl({showCompass: false}), "top-right");
  let readyResolve;
  const ready = new Promise(resolve => {readyResolve = resolve;});
  const sourceId = name => `w17-${name}`;
  function installLayers() {
    if (disposed) return;
    for (const name of LAYER_NAMES) if (!map.getSource(sourceId(name))) map.addSource(sourceId(name), {type: "geojson", data: data.get(name)});
    const line = (name, color, width, extra = {}) => ({id: sourceId(name), source: sourceId(name), type: "line", paint: {"line-color": color, "line-width": width, ...extra}});
    const layers = [
      {id: sourceId("coverage"), source: sourceId("coverage"), type: "line", paint: {"line-color": "#587063", "line-width": 1.5, "line-dasharray": [5, 3]}},
      ...["freight", "zones"].map(name => ({id: sourceId(name), source: sourceId(name), type: "fill", paint: {"fill-color": "#609c8d", "fill-opacity": 0.16}})),
      line("roads", "#87928c", 2),
      {id: sourceId("hazards"), source: sourceId("hazards"), type: "circle", filter: ["==", ["geometry-type"], "Point"], paint: {"circle-color": "#3f829e", "circle-radius": 6}},
      {id: "w17-hazard-areas", source: sourceId("hazards"), type: "fill", filter: ["==", ["geometry-type"], "Polygon"], paint: {"fill-color": "#3f829e", "fill-opacity": 0.25}},
      line("affected", "#c68a42", 4), line("load", "#388f79", 3),
      line("baseline", "#6c7770", 5, {"line-dasharray": [2, 2]}), line("route", "#c94b12", 5),
      line("edits", ["case", ["==", ["get", "blocked"], true], "#b53030", "#a56d10"], 6, {"line-dasharray": [2, 1]}),
      line("connections", "#596f8b", 2, {"line-dasharray": [2, 3]}),
      line("selection", "#5445a3", 3, {"line-dasharray": [2, 2]}),
      {id: sourceId("endpoints"), source: sourceId("endpoints"), type: "circle", paint: {"circle-color": ["match", ["get", "side"], "origin", "#236b54", "#b94323"], "circle-radius": 8, "circle-stroke-color": "#fff", "circle-stroke-width": 2}},
    ];
    for (const layer of layers) if (!map.getLayer(layer.id)) map.addLayer(layer);
    for (const [name, collection] of data) map.getSource(sourceId(name))?.setData(collection);
    for (const [name, visible] of visibility) setLayerVisibility(name, visible);
  }
  const same = c => context && c && c.pack === context.pack && c.graphVersion === context.graphVersion && c.generation === context.generation;
  function setContext(next) {
    if (disposed) return;
    const changed = !context || context.pack !== next.pack || context.graphVersion !== next.graphVersion;
    const calculationChanged = !context || context.generation !== next.generation;
    const selectionChanged = !context || context.analyticsIdentity !== next.analyticsIdentity;
    context = {...next};
    for (const name of LAYER_NAMES) if (changed || (calculationChanged && !["roads", "coverage"].includes(name) && !analytical.has(name)) || (selectionChanged && analytical.has(name))) {
      data.set(name, emptyCollection()); if (loaded) map.getSource(sourceId(name))?.setData(data.get(name));
    }
    if (changed) popup?.remove();
  }
  function updateLayers({context: next, collections}) {
    if (disposed || !same(next)) return false;
    for (const [name, collection] of Object.entries(collections)) {
      if (!data.has(name) || (analytical.has(name) && (!context.analyticsIdentity || next.analyticsIdentity !== context.analyticsIdentity))) continue;
      if (data.get(name) === collection) continue;
      data.set(name, collection);
      if (loaded) map.getSource(sourceId(name))?.setData(collection);
    }
    return true;
  }
  function clearLayers(names = LAYER_NAMES) {
    for (const name of names) if (data.has(name)) {data.set(name, emptyCollection()); if (loaded) map.getSource(sourceId(name))?.setData(data.get(name));}
    popup?.remove();
  }
  function setLayerVisibility(name, visible) {
    if (name === "basemap") {if (map.getLayer("w17-basemap")) map.setLayoutProperty("w17-basemap", "visibility", visible ? "visible" : "none"); return;}
    visibility.set(name, Boolean(visible));
    for (const id of [sourceId(name), ...(name === "hazards" ? ["w17-hazard-areas"] : [])]) if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
  }
  function fitRoute(geometry, {padding = 45} = {}) {
    if (!geometry || !loaded || disposed) return;
    const bounds = collectionBounds({features: [{geometry}]});
    if (bounds) map.fitBounds(bounds, {padding, maxZoom: 16, duration: 0});
  }
  const click = event => {
    const features = map.queryRenderedFeatures(event.point, {layers: LAYER_NAMES.map(sourceId).filter(id => map.getLayer(id))});
    const edge = features.find(f => f.properties?.edge_id);
    if (onPoint({lat: event.lngLat.lat, lon: event.lngLat.lng})) return;
    if (edge) onEdge(String(edge.properties.edge_id));
    const object = features.find(f => !["w17-endpoints", "w17-connections"].includes(f.layer?.id));
    if (object && lib.Popup) {
      const content = container.ownerDocument.createElement("div");
      const p = object.properties ?? {};
      content.textContent = p.edge_id ? `Направленный переход ${p.edge_id}` : p.name ?? p.source_record_id ?? p.zone_id ?? "Объект выбранного набора";
      popup?.remove(); popup = new lib.Popup().setLngLat(event.lngLat).setDOMContent(content).addTo(map);
    }
  };
  map.on("click", click);
  map.on("load", () => {if (disposed) return; loaded = true; installLayers(); onStatus({status: "ready", message: enabled ? "Карта OpenStreetMap" : "Подложка выключена; данные проекта доступны."}); readyResolve();});
  map.on("style.load", () => {if (loaded && !disposed) installLayers();});
  map.on("error", event => {
    if (!disposed) onStatus({status: "warning", message: event.sourceId === "w17-basemap" || String(event.error?.message).includes("tile")
      ? "Подложка временно недоступна. Маршруты и таблицы сохранены." : "Ошибка отображения карты. Текстовые результаты доступны."});
  });
  const contextLost = () => onStatus({status: "error", message: "WebGL недоступен. Результаты и таблицы доступны в панели."});
  map.getCanvas().addEventListener("webglcontextlost", contextLost);
  const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => map.resize());
  observer?.observe(container);
  return {ready, installLayers, setContext, updateLayers, clearLayers, setLayerVisibility, fitRoute,
    fitCoverage(bbox) {if (loaded && bbox) map.fitBounds([[bbox[0], bbox[1]], [bbox[2], bbox[3]]], {padding: 35, duration: 0});},
    resize() {if (!disposed) map.resize();},
    retryBasemap() {if (!disposed) {map.setStyle(style); onStatus({status: "loading", message: "Повторная загрузка подложки…"});}},
    dispose() {if (disposed) return; disposed = true; observer?.disconnect(); popup?.remove(); map.getCanvas().removeEventListener("webglcontextlost", contextLost); map.off("click", click); map.remove(); readyResolve();},
  };
}
