import { emptyCollection, validateRoads, collectionBounds } from '../map/road-map.js';
import { demoNodes } from './demo-nodes.js';
import { LARGE_ROAD_LAYER, prepareRoadParts } from './road-layer.js';
import { validateGeometry } from '../hazards/hazard-map.js';

export const GROUPS = Object.freeze({
  coverage: { label: 'Граница территории (bbox)', color: '#64748b', dash: true },
  analytics: { label: 'Аналитические области', color: '#a78bfa' },
  freight: { label: 'Грузовые зоны', color: '#609c8d' },
  zones: { label: 'Границы грузовых зон', color: '#609c8d' },
  roads: { label: 'Дорожная сеть', color: '#94a3b8' },
  loads: { label: 'Нагрузка рёбер', color: '#9b72cb' },
  hazards: { label: 'Угрозы', color: '#38a4e8' },
  affected: { label: 'Затронутые дороги', color: '#c68a42' },
  load: { label: 'Нагрузка по рёбрам', color: '#388f79' },
  closures: { label: 'Перекрытые участки', color: '#e33145', dash: true },
  baseline: { label: 'Исходный / альтернативный маршрут', color: '#777e87', dash: true },
  route: { label: 'Основной маршрут', color: '#f5820a' },
  edits: { label: 'Ручной риск', color: '#b17b16', dash: true },
  connections: { label: 'Привязка к сети', color: '#596f8b', dash: true },
  demoNodes: { label: 'Учебные узлы', color: '#7349c7' },
  endpoints: { label: 'Точки А и Б', color: '#f5820a' },
  selection: { label: 'Выбранный объект', color: '#2563eb' },
});
const sourceId = name => `fdr-${name}`;
const groupForSource = id => id.startsWith('fdr-roads-part-') ? 'roads' : id.startsWith('fdr-') ? id.slice(4) : '';
const polygon = ['==', ['geometry-type'], 'Polygon'];
const point = ['==', ['geometry-type'], 'Point'];
const line = ['==', ['geometry-type'], 'LineString'];
export function layerDefinitions() {
  const groups = Object.entries(GROUPS);
  // Keep the blocked segment visible where it overlaps either route.
  const [closure] = groups.splice(groups.findIndex(([name]) => name === 'closures'), 1);
  groups.splice(groups.findIndex(([name]) => name === 'route') + 1, 0, closure);
  return groups.flatMap(([name, {color, dash}]) => {
    const source = sourceId(name), layers = [];
    if (['coverage', 'analytics', 'freight', 'zones', 'hazards', 'selection'].includes(name)) {
      layers.push({id: `${source}-fill`, source, type: 'fill', filter: polygon,
        paint: {'fill-color': color, 'fill-opacity': name === 'coverage' ? 0.035 : 0.23}});
    }
    if (!['endpoints', 'demoNodes'].includes(name)) layers.push({id: `${source}-line`, source, type: 'line',
      filter: ['any', line, polygon],
      paint: {'line-color': color, 'line-width': ['route', 'baseline', 'closures'].includes(name) ? 4 : 2,
        ...(dash ? {'line-dasharray': [2, 1.5]} : {})}});
    if (['hazards', 'endpoints', 'demoNodes', 'selection'].includes(name)) layers.push({
      id: `${source}-point`, source, type: 'circle', filter: point,
      paint: {'circle-color': color, 'circle-radius': name === 'endpoints' ? 9 : 6,
        'circle-stroke-color': '#ffffff', 'circle-stroke-width': 2},
    });
    return layers;
  });
}
const stable = value => JSON.stringify(sort(value));
function sort(v) {
  if (Array.isArray(v)) return v.map(sort);
  if (v && typeof v === 'object') return Object.fromEntries(Object.keys(v).sort().map(k => [k, sort(v[k])]));
  return v;
}
function checkedContext(c) {
  if (!c || typeof c.pack !== 'string' || !c.pack.trim() || typeof c.graphVersion !== 'string'
      || !c.graphVersion.trim() || !Number.isSafeInteger(c.generation) || c.generation < 0) {
    throw new Error('Требуются pack, graphVersion и generation');
  }
  return structuredClone(c);
}
function validateCollection(name, value, context) {
  if (value?.type !== 'FeatureCollection' || !Array.isArray(value.features)) throw new Error('Ожидается GeoJSON FeatureCollection');
  if (value.graph_version !== undefined && value.graph_version !== context.graphVersion) throw new Error('Несовместимая версия графа');
  if (value.data_pack !== undefined && value.data_pack !== context.pack) throw new Error('Несовместимая территория');
  if (name === 'roads') validateRoads(value);
  if (['route', 'baseline'].includes(name) && value.graph_version !== context.graphVersion) throw new Error('Маршрут требует graph_version');
  if (['analytics', 'freight', 'zones', 'affected', 'load'].includes(name) && (name === 'analytics' || value.features.length) && !context.analyticsIdentity) throw new Error('Аналитика требует analyticsIdentity');
  for (const f of value.features) {
    if (f?.type !== 'Feature') throw new Error('Некорректный GeoJSON Feature');
    // validateRoads already checks every LineString coordinate and WGS84 bound.
    if (name !== 'roads') validateGeometry(f.geometry);
    for (const key of ['node_id', 'edge_id', 'physical_node_id']) {
      if (f.properties?.[key] !== undefined && typeof f.properties[key] !== 'string') throw new Error('IDs должны быть строками');
    }
    const allowed = ['coverage', 'analytics', 'freight', 'zones'].includes(name) ? ['Polygon', 'MultiPolygon']
      : ['roads', 'route', 'baseline', 'closures', 'affected', 'load', 'loads', 'edits', 'connections'].includes(name) ? ['LineString']
      : name === 'endpoints' ? ['Point'] : null;
    if (allowed && !allowed.includes(f.geometry.type)) throw new Error(`Неподдерживаемая геометрия ${name}`);
  }
  return structuredClone(value);
}
export function basemapStyle(config = {}, fallback = false) {
  if (!fallback && config.enabled !== false && config.styleUrl) return config.styleUrl;
  const sources = {}, layers = [{id: 'fdr-background', type: 'background', paint: {'background-color': '#f1f4f5'}}];
  if (!fallback && config.enabled !== false) {
    sources['fdr-basemap'] = {type: 'raster', tiles: config.tiles ?? ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256, minzoom: config.minZoom ?? 0, maxzoom: config.maxZoom ?? 19,
      attribution: config.attribution ?? '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'};
    layers.push({id: 'fdr-basemap', source: 'fdr-basemap', type: 'raster',
      paint: {'raster-saturation': -0.65, 'raster-contrast': -0.1, 'raster-opacity': 0.72}});
  }
  return {version: 8, sources, layers};
}

// Shell is the sole owner. Views receive this adapter, never a raw Map instance.
export function createMap({container, config = {}, onStatus = () => {}, onSelect = () => {}, onPoint = () => false, maplibre = globalThis.maplibregl}) {
  if (!maplibre?.Map) throw new Error('MapLibre не загружен');
  let map;
  try { map = new maplibre.Map({container, style: basemapStyle(config), center: config.center ?? [-95.373, 29.753],
    zoom: config.zoom ?? 13, attributionControl: false}); }
  catch (error) { onStatus({state: 'webgl-error', message: 'Карта недоступна: не удалось запустить WebGL.'}); throw error; }
  const definitions = layerDefinitions();
  const roadLayerIndex = definitions.findIndex(layer => layer.source === sourceId('roads'));
  const roadLayer = definitions[roadLayerIndex];
  const nextRoadLayerId = definitions[roadLayerIndex + 1].id;
  const subscribers = new Set();
  function snapshot() { return Object.fromEntries(Object.keys(GROUPS).map(name => [name, {visible: visibility[name], count: name === 'roads' && roadParts.length ? roadCount : data[name].features.length}])); }
  function notify() { const state = snapshot(); for (const listener of subscribers) listener(state); }
  const data = Object.fromEntries(Object.keys(GROUPS).map(n => [n, emptyCollection()]));
  const visibility = Object.fromEntries(Object.keys(GROUPS).map(n => [n, true]));
  const pins = new Map();
  let basemapVisible = true;
  let context = null, disposed = false, popup = null, styleReady = false, settled = false, degraded = false;
  let roadRenderStart = null;
  const pendingLayers = new Set();
  let roadEpoch = 0, roadParts = [], roadCount = 0;
  function allLayers() {
    return [...definitions, ...roadParts.slice(1).map(part => part.layer)];
  }
  function installRoadParts() {
    for (const {layer, url} of roadParts.slice(1)) {
      if (!map.getSource(layer.source)) map.addSource(layer.source, {type: 'geojson', data: url});
      if (!map.getLayer(layer.id)) map.addLayer({...layer, layout: {visibility: visibility.roads ? 'visible' : 'none'}}, nextRoadLayerId);
    }
  }
  const sourcesLoaded = name => (name === 'roads' && roadParts.length
    ? roadParts.map(part => part.layer.source) : [sourceId(name)]).every(id => map.isSourceLoaded?.(id));
  function cancelRoadPreparation() {
    roadEpoch++;
    if (styleReady) {
      for (const {layer} of roadParts.slice(1)) {
        if (map.getLayer(layer.id)) map.removeLayer(layer.id);
        if (map.getSource(layer.source)) map.removeSource(layer.source);
      }
    }
    for (const {url} of roadParts) URL.revokeObjectURL(url);
    roadParts = []; roadCount = 0;
  }
  function roadSourceData(name) {
    return name === 'roads' && roadParts.length ? roadParts[0].url : data[name];
  }
  function refreshRoadPaint() {
    if (!styleReady || !map.getLayer('fdr-roads-line')) return;
    const synthetic = context?.pack === 'dev-mini';
    map.setPaintProperty?.('fdr-roads-line', 'line-color', synthetic ? '#7349c7' : GROUPS.roads.color);
    map.setPaintProperty?.('fdr-roads-line', 'line-width', synthetic ? 3 : 2);
  }
  function setDemoNodes() {
    const next = context?.pack === demoNodes.data_pack && context.graphVersion === demoNodes.graph_version;
    data.demoNodes = next ? demoNodes : emptyCollection();
    refreshRoadPaint();
    flush(['demoNodes']);
    notify();
  }
  let resolveReady, rejectReady;
  const ready = new Promise((resolve, reject) => { resolveReady = resolve; rejectReady = reject; });
  // Avoid an unhandled rejection if the shell is destroyed before awaiting ready.
  ready.catch(() => {});
  const report = (state, message) => { if (!disposed) onStatus({state, message}); };
  const closePopup = () => { popup?.remove(); popup = null; };
  function installLayers() {
    if (disposed || !styleReady) return false;
    for (const name of Object.keys(GROUPS)) {
      if (!map.getSource(sourceId(name))) map.addSource(sourceId(name), {type: 'geojson', data: emptyCollection()});
    }
    for (const def of definitions) {
      if (!map.getLayer(def.id)) map.addLayer({...def, layout: {visibility: visibility[def.source.slice(4)] ? 'visible' : 'none'}});
    }
    installRoadParts();
    for (const layer of map.getStyle?.().layers ?? [{id: 'fdr-basemap'}]) {
      if (!allLayers().some(d => d.id === layer.id) && layer.id !== 'fdr-background' && map.getLayer(layer.id)) map.setLayoutProperty(layer.id, 'visibility', basemapVisible ? 'visible' : 'none');
    }
    return true;
  }
  function syncPins() {
    if (!maplibre.Marker) return;
    const present = new Set();
    for (const f of data.endpoints.features) {
      const side = f.properties?.side;
      if (!['origin', 'destination'].includes(side)) continue;
      present.add(side);
      if (!pins.has(side)) {
        const element = container.ownerDocument.createElement('div');
        element.className = 'fdr-endpoint-marker endpoint-pin'; element.textContent = side === 'origin' ? 'A' : 'Б'; element.setAttribute('aria-label', `Точка ${element.textContent}`);
        pins.set(side, new maplibre.Marker({element, anchor: 'bottom'}).setLngLat(f.geometry.coordinates).addTo(map));
      } else pins.get(side).setLngLat(f.geometry.coordinates);
      pins.get(side).getElement().style.display = visibility.endpoints ? '' : 'none';
    }
    for (const [side, marker] of pins) if (!present.has(side)) { marker.remove(); pins.delete(side); }
  }
  function flush(names) {
    if (!styleReady || disposed) return;
    if (names.includes('roads')) installRoadParts();
    for (const name of names) {map.getSource(sourceId(name))?.setData(roadSourceData(name)); if (container.dataset) pendingLayers.add(name);}
    if (pendingLayers.size) container.dataset.layersState = 'loading';
  }
  function clearLayers(names = Object.keys(GROUPS)) {
    if (disposed) return;
    if (!Array.isArray(names) || names.some(n => !Object.hasOwn(GROUPS, n))) throw new Error('Неизвестный слой');
    if (names.includes('roads')) cancelRoadPreparation();
    names.forEach(n => { data[n] = emptyCollection(); });
    if (names.includes('roads')) { roadRenderStart = null; if (container.dataset) { container.dataset.roadsState = 'empty'; container.dataset.roadsFeatures = '0'; container.dataset.roadsParts = '0'; delete container.dataset.roadsReadyMs; } }
    if (names.includes('endpoints')) syncPins();
    closePopup(); onSelect(null); flush(names); notify();
  }
  function beginRoadPreparation(collection) {
    cancelRoadPreparation();
    const token = roadEpoch;
    const current = () => !disposed && roadEpoch === token;
    data.roads = emptyCollection();
    if (container.dataset) container.dataset.roadsState = 'preparing';
    // Clear previous geometry before any asynchronous work.
    flush(['roads']);
    void prepareRoadParts(collection, current).then(parts => {
      if (!current() || !parts) return;
      roadParts = parts.map((part, index) => {
        const source = `fdr-roads-part-${index}`;
        const layer = index ? {...roadLayer, source, id: `${source}-line`} : roadLayer;
        return {url: URL.createObjectURL(part), layer};
      });
      roadCount = collection.features.length;
      if (container.dataset) container.dataset.roadsState = 'loading';
      flush(['roads']);
      notify();
    }).catch(error => {
      if (current()) {
        report('data-error', `Не удалось подготовить дорожную сеть: ${error.message}`);
      }
    });
  }
  function onStyle() {
    if (disposed) return;
    styleReady = true; installLayers(); refreshRoadPaint(); flush(Object.keys(GROUPS));
    if (!settled) { settled = true; resolveReady(); }
    report(degraded ? 'tiles-error' : 'ready', degraded
      ? 'Подложка недоступна. Данные сохранены; повторите загрузку подложки.' : 'Карта готова');
  }
  function onError(event) {
    if (disposed) return;
    // Overlay errors must never be misreported as an OSM failure.
    const id = event.sourceId ?? event.source?.id;
    if (typeof id === 'string' && Object.hasOwn(GROUPS, groupForSource(id))) {
      report('data-error', 'Не удалось отобразить слой данных.'); return;
    }
    if (degraded) return;
    degraded = true;
    report('tiles-error', 'Подложка недоступна. Данные сохранены; повторите загрузку подложки.');
    // A failed tile must not remove successfully loaded tiles or project overlays.
    // Only an unavailable external style needs a local replacement to become usable.
    if (!styleReady && config.styleUrl) map.setStyle(basemapStyle(config, true));
  }
  function onClick(event) {
    if (disposed || !styleReady) return;
    if (onPoint({lat: event.lngLat.lat, lon: event.lngLat.lng})) { closePopup(); return; }
    const layers = allLayers().filter(d => visibility[groupForSource(d.source)] && map.getLayer(d.id)).map(d => d.id);
    const features = layers.length ? map.queryRenderedFeatures(event.point, {layers}) : [];
    const f = features[0] ?? null;
    closePopup();
    if (!f) { onSelect(null); return; }
    const name = groupForSource(f.layer.source);
    const doc = map.getContainer().ownerDocument;
    const card = doc.createElement('div'); card.className = 'fdr-popup';
    const title = doc.createElement('strong'); title.textContent = GROUPS[name]?.label ?? 'Объект'; card.append(title);
    for (const key of ['name', 'label', 'id', 'edge_id', 'node_id', 'source', 'source_code', 'geometry_method', 'type', 'start_at', 'end_at', 'computed_at', 'tonnage', 'risk_override', 'snap_distance_m', 'zone_id', 'source_record_id', 'outbound_tonnage']) {
      if (f.properties?.[key] == null) continue;
      const row = doc.createElement('p'); const labels = {zone_id:'Зона',source_record_id:'Запись источника',outbound_tonnage:'Исходящий объём, т',name: 'Название', label: 'Объект', id: 'ID', edge_id: 'Ребро', node_id: 'Узел', source: 'Источник', source_code: 'Источник', geometry_method: 'Геометрия', type: 'Тип', start_at: 'Начало события', end_at: 'Окончание', computed_at: 'Расчёт', tonnage: 'Нагрузка по ребру, т', risk_override: 'Ручной риск', snap_distance_m: 'Привязка, м'}; row.textContent = `${labels[key]}: ${String(f.properties[key]).slice(0, 400)}`; card.append(row);
    }
    if (name === 'coverage') { const p = doc.createElement('p'); p.textContent = 'Bbox не гарантирует наличие дороги или маршрута.'; card.append(p); }
    if (name === 'hazards' && context?.pack === 'eu-nl-de-be-2024') { const p = doc.createElement('p'); p.textContent = 'Центроид GDACS, не контур затопления. Воздействие на дорогу не рассчитано.'; card.append(p); }
    if (name === 'closures' || f.properties?.blocked === true) { const p = doc.createElement('p'); p.textContent = 'Ручное сценарное перекрытие. Не подтверждает фактическое закрытие дороги.'; card.append(p); }
    popup = new maplibre.Popup({maxWidth: '300px'}).setLngLat(event.lngLat).setDOMContent(card).addTo(map);
    onSelect({group: name, feature: f, features, context: structuredClone(context)});
  }
  function onLost(event) { (event.originalEvent ?? event).preventDefault?.(); report('webgl-error', 'WebGL недоступен. Таблицы остаются доступны; перезагрузите карту.'); }
  function onRestored() { report(degraded ? 'tiles-error' : 'ready', 'Отображение карты восстановлено.'); }
  function onRender() {
    if (pendingLayers.size && styleReady && container.dataset?.roadsState !== 'preparing' && [...pendingLayers].every(sourcesLoaded)) {container.dataset.layersState = 'ready'; pendingLayers.clear();}
    if (!roadRenderStart || !styleReady || container.dataset?.roadsState === 'preparing' || !sourcesLoaded('roads')) return;
    Object.assign(container.dataset, {roadsState:'ready', roadsReadyMs:String(performance.now() - roadRenderStart.at), roadsGraph:roadRenderStart.graph, roadsFeatures:String(roadRenderStart.features), roadsParts:String(roadParts.length || 1)});
    roadRenderStart = null;
  }
  map.addControl(new maplibre.AttributionControl({compact: false, customAttribution: config.attribution ?? 'Дороги © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'}), 'bottom-right');
  map.addControl(new maplibre.NavigationControl({showCompass: false}), 'bottom-right');
  map.on('style.load', onStyle); map.on('error', onError); map.on('click', onClick);
  map.on('webglcontextlost', onLost); map.on('webglcontextrestored', onRestored);
  map.on('render', onRender);
  const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { if (!disposed) map.resize(); }) : null;
  observer?.observe(map.getContainer());
  return {
    ready, installLayers, clearLayers,
    subscribe(listener) { if (disposed) return () => {}; subscribers.add(listener); listener(snapshot()); return () => subscribers.delete(listener); },
    setContext(next) {
      if (disposed) return false;
      next = checkedContext(next);
      if (context && next.generation < context.generation) return false;
      if (context && stable(next) !== stable(context) && next.generation === context.generation) throw new Error('Смена контекста требует нового generation');
      if (stable(next) !== stable(context)) {
        const sameSnapshot = context?.pack === next.pack && context?.graphVersion === next.graphVersion;
        const sameAnalytics = sameSnapshot && stable(context?.analyticsIdentity) === stable(next.analyticsIdentity);
        const analytical = ['analytics', 'freight', 'zones', 'hazards', 'affected', 'load', 'loads'];
        clearLayers(Object.keys(GROUPS).filter(name => !(sameSnapshot && ['roads', 'coverage'].includes(name)) && !(sameAnalytics && analytical.includes(name))));
      }
      context = next; setDemoNodes(); return true;
    },
    updateLayers({context: incoming, collections}) {
      if (disposed || !context || stable(incoming) !== stable(context)) return false;
      const startedAt = performance.now();
      const pending = {};
      let deferredRoads;
      for (const [name, collection] of Object.entries(collections)) {
        if (!Object.hasOwn(GROUPS, name)) throw new Error('Неизвестный слой');
        if (name === 'roads' && collection?.features?.length >= LARGE_ROAD_LAYER) {
          if (collection.graph_version !== context.graphVersion || (collection.data_pack !== undefined && collection.data_pack !== context.pack)) throw Error('Несовместимая версия дорог');
          deferredRoads = collection;
        } else {
          pending[name] = validateCollection(name, collection, context);
        }
      }
      if (pending.roads) cancelRoadPreparation();
      const roadCollection = deferredRoads ?? pending.roads;
      if (roadCollection?.features.length && container.dataset) { roadRenderStart = {at:startedAt, graph:context.graphVersion, features:roadCollection.features.length}; container.dataset.roadsState = 'loading'; }
      if (deferredRoads) beginRoadPreparation(deferredRoads);
      Object.assign(data, pending); if (pending.endpoints) syncPins(); closePopup(); flush(Object.keys(pending)); notify();
      if (roadCollection?.features.length && container.dataset) container.dataset.roadsSubmitMs = String(performance.now() - startedAt);
      return true;
    },
    setLayerVisibility(name, visible) {
      if (disposed) return;
      if (name === 'basemap') {
        if (typeof visible !== 'boolean') throw new Error('Некорректная видимость подложки');
        basemapVisible = visible; if (styleReady) installLayers(); return;
      }
      if (!Object.hasOwn(GROUPS, name) || typeof visible !== 'boolean') throw new Error('Некорректная видимость слоя');
      visibility[name] = visible; closePopup(); onSelect(null); notify();
      if (name === 'endpoints') syncPins();
      if (styleReady) allLayers().filter(d => groupForSource(d.source) === name).forEach(d => map.setLayoutProperty(d.id, 'visibility', visible ? 'visible' : 'none'));
    },
    fitRoute(geometry, {padding = 48} = {}) {
      if (disposed || !geometry) return false;
      validateGeometry(geometry);
      const bounds = collectionBounds({features: [{geometry}]});
      if (!bounds) return false;
      map.fitBounds(bounds, {padding, maxZoom: 16, duration: 0}); return true;
    },
    resize() { if (!disposed) map.resize(); },
    retryBasemap() { if (!disposed) { degraded = false; styleReady = false; report('loading', 'Загрузка подложки…'); map.setStyle(basemapStyle(config)); } },
    dispose() {
      if (disposed) return;
      disposed = true; cancelRoadPreparation(); subscribers.clear(); observer?.disconnect(); closePopup();
      pendingLayers.clear();
      for (const pin of pins.values()) pin.remove(); pins.clear();
      map.off('style.load', onStyle); map.off('error', onError); map.off('click', onClick);
      map.off('webglcontextlost', onLost); map.off('webglcontextrestored', onRestored);
      map.off('render', onRender);
      if (!settled) { settled = true; rejectReady(new Error('Карта закрыта')); }
      map.remove();
    },
  };
}
