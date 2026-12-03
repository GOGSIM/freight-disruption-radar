import test from 'node:test';
import assert from 'node:assert/strict';
import { createMap, layerDefinitions, basemapStyle } from '../src/features/shared-map/shared-map.js';
class MapFake {
  static last;
  constructor(options) { MapFake.last = this; this.options = options; this.sources = {}; this.layers = {}; this.events = {}; this.removes = 0; }
  addControl() {}
  getContainer() { return {}; }
  on(e, f) { (this.events[e] ??= new Set()).add(f); }
  off(e, f) { this.events[e]?.delete(f); }
  fire(e, value = {}) { for (const f of this.events[e] ?? []) f(value); }
  getSource(id) { return this.sources[id]; }
  addSource(id, config) { assert.ok(!this.sources[id]); this.sources[id] = {...config, setData(data) { this.data = data; }}; }
  getLayer(id) { return this.layers[id]; }
  getStyle() {return {layers:Object.values(this.layers)};}
  removeLayer(id) { delete this.layers[id]; }
  removeSource(id) { delete this.sources[id]; }
  addLayer(layer) { assert.ok(!this.layers[layer.id]); this.layers[layer.id] = structuredClone(layer); }
  setLayoutProperty(id, key, value) { this.layers[id].layout[key] = value; }
  setStyle(style) { this.style = style; this.sources = {}; this.layers = {}; }
  fitBounds(bounds, options) { this.fit = {bounds, options}; }
  resize() {}
  remove() { this.removes++; }
}
const library = {Map: MapFake, AttributionControl: class {}, NavigationControl: class {}};
const context = {pack: 'dev-mini', graphVersion: 'dev-mini-v1', generation: 1};
const geometry = {type: 'LineString', coordinates: [[-95.4, 29.75], [-95.34, 29.77]]};
const roads = {type: 'FeatureCollection', graph_version: context.graphVersion,
  features: [{type: 'Feature', properties: {edge_id: '9007199254740993'}, geometry}]};
function setup() { const statuses = []; const adapter = createMap({container: {}, maplibre: library, onStatus: s => statuses.push(s)}); return {adapter, map: MapFake.last, statuses}; }
test('OSM configured, optional tiles/style and disabled mode are honored', () => {
  assert.match(basemapStyle().sources['fdr-basemap'].tiles[0], /tile.openstreetmap.org/);
  assert.deepEqual(basemapStyle({enabled: false}).sources, {});
  assert.equal(basemapStyle({styleUrl: '/style.json'}), '/style.json');
  assert.deepEqual(basemapStyle({}, true).sources, {});
});
test('layer order, idempotency and updates queued before style load', async () => {
  const {adapter: a, map} = setup(); a.setContext(context);
  assert.equal(a.updateLayers({context, collections: {roads}}), true);
  map.fire('style.load'); await a.ready; a.installLayers();
  assert.equal(Object.keys(map.layers).length, layerDefinitions().length);
  assert.equal(map.sources['fdr-roads'].data.features[0].properties.edge_id, '9007199254740993');
  const ids = Object.keys(map.layers);
  assert.ok(ids.indexOf('fdr-roads-line') < ids.indexOf('fdr-hazards-fill'));
  assert.ok(ids.indexOf('fdr-baseline-line') < ids.indexOf('fdr-route-line'));
  assert.ok(ids.indexOf('fdr-route-line') < ids.indexOf('fdr-closures-line'),
    'a scenario closure must remain visible over coincident route geometry');
  assert.ok(ids.indexOf('fdr-closures-line') < ids.indexOf('fdr-endpoints-point'));
  a.dispose();
});
test('cross-pack, generation and analytic identity invalidate old data', () => {
  const {adapter: a, map} = setup(); map.fire('style.load'); a.setContext(context); a.updateLayers({context, collections: {roads}});
  const next = {...context, pack: 'eu', graphVersion: 'eu-v2', generation: 2};
  a.setContext(next); assert.equal(map.sources['fdr-roads'].data.features.length, 0);
  assert.equal(a.updateLayers({context, collections: {roads}}), false);
  assert.equal(a.setContext(context), false);
  assert.throws(() => a.setContext({...next, pack: 'other'}), /generation/);
  const analytic = {...next, generation: 3, analyticsIdentity: {run: 'a', filters: {period: 2024}}};
  a.setContext(analytic); a.setContext({...analytic, generation: 4, analyticsIdentity: {run: 'b'}});
  assert.equal(a.updateLayers({context: analytic, collections: {analytics: {type: 'FeatureCollection', features: []}}}), false);
  a.dispose();
});
test('malformed data rejects atomically, bigint IDs stay strings and wrong route graph rejects', () => {
  const {adapter: a, map} = setup(); map.fire('style.load'); a.setContext(context);
  assert.throws(() => a.updateLayers({context, collections: {roads, route: {...roads, graph_version: 'wrong'}}}));
  assert.equal(map.sources['fdr-roads'].data.features.length, 0);
  const invalid = structuredClone(roads); invalid.features[0].properties.edge_id = 9007199254740992;
  assert.throws(() => a.updateLayers({context, collections: {roads: invalid}}));
  assert.throws(() => a.updateLayers({context, collections: {analytics: {type: 'FeatureCollection', features: []}}}));
  a.dispose();
});
test('tile failure and retry preserve overlays and visibility through style replacement', () => {
  const {adapter: a, map, statuses} = setup(); map.fire('style.load'); a.setContext(context);
  a.updateLayers({context, collections: {roads}}); a.setLayerVisibility('roads', false);
  map.fire('error', {sourceId: 'fdr-basemap'}); map.fire('style.load');
  assert.equal(statuses.at(-1).state, 'tiles-error');
  assert.equal(map.sources['fdr-roads'].data.features.length, 1);
  assert.equal(map.layers['fdr-roads-line'].layout.visibility, 'none');
  a.retryBasemap(); map.fire('style.load');
  assert.equal(map.sources['fdr-roads'].data.features.length, 1);
  assert.equal(statuses.at(-1).state, 'ready');
  map.fire('error', {sourceId: 'fdr-roads'}); assert.equal(statuses.at(-1).state, 'data-error');
  a.dispose();
});
test('zero/unreachable fit does not invent geometry; dispose removes handlers once', async () => {
  const {adapter: a, map} = setup(); assert.equal(a.fitRoute(null), false); assert.equal(map.fit, undefined);
  assert.equal(a.fitRoute(geometry), true); assert.deepEqual(map.fit.bounds, [[-95.4, 29.75], [-95.34, 29.77]]);
  a.dispose(); a.dispose(); await assert.rejects(a.ready, /закрыта/);
  assert.equal(map.removes, 1); assert.ok(Object.values(map.events).every(s => s.size === 0));
  assert.equal(a.updateLayers({context, collections: {roads}}), false);
});
test('a failed raster tile preserves the current style and already loaded data', () => {
  const {adapter: a, map} = setup(); map.fire('style.load'); a.setContext(context);
  a.updateLayers({context, collections: {roads}});
  const source = map.getSource('fdr-roads');
  map.fire('error', {sourceId: 'fdr-basemap'});
  assert.equal(map.style, undefined, 'must not call setStyle on individual tile error');
  assert.equal(map.getSource('fdr-roads'), source);
  assert.equal(source.data.features.length, 1);
  a.dispose();
});
test('controls subscribers track availability, visibility, clearing and unsubscribe', () => {
  const {adapter: a, map} = setup(); map.fire('style.load');
  const states = []; const off = a.subscribe(s => states.push(s));
  assert.equal(states.at(-1).roads.count, 0);
  a.setContext(context); a.updateLayers({context, collections: {roads}});
  assert.equal(states.at(-1).roads.count, 1);
  a.setLayerVisibility('roads', false); assert.equal(states.at(-1).roads.visible, false);
  a.clearLayers(); assert.equal(states.at(-1).roads.count, 0);
  const count = states.length; off(); a.setLayerVisibility('roads', true); assert.equal(states.length, count);
  a.dispose();
});

test('endpoint and polygon clicks consume the event before edge selection or popup', async () => {
  const selected = [], points = [];
  const a = createMap({container: {}, maplibre: library, onSelect: s => selected.push(s), onPoint: p => { points.push(p); return true; }});
  const map = MapFake.last; map.fire('style.load'); await a.ready; a.setContext(context); selected.length = 0;
  map.queryRenderedFeatures = () => { throw Error('consumed point must not select a road'); };
  map.fire('click', {point: {x: 2, y: 3}, lngLat: {lng: -95.4, lat: 29.75}});
  assert.deepEqual(points, [{lat: 29.75, lon: -95.4}]); assert.deepEqual(selected, []);
  a.dispose();
});

test('generation changes retain immutable roads but clear route and changed analytics', () => {
  const {adapter: a, map} = setup(); map.fire('style.load');
  const first = {...context, analyticsIdentity: 'run-a'}; a.setContext(first);
  const area = {type: 'FeatureCollection', features: [{type: 'Feature', properties: {}, geometry: {type: 'Polygon', coordinates: [[[0,0],[1,0],[1,1],[0,0]]]}}]};
  a.updateLayers({context: first, collections: {roads, route: roads, freight: area}});
  const original = map.sources['fdr-roads'].data;
  const next = {...first, generation: 2, analyticsIdentity: 'run-b'}; a.setContext(next);
  assert.equal(map.sources['fdr-roads'].data, original);
  assert.equal(map.sources['fdr-route'].data.features.length, 0);
  assert.equal(map.sources['fdr-freight'].data.features.length, 0);
  assert.equal(a.updateLayers({context: first, collections: {route: roads}}), false);
  a.dispose();
});

test('MapLibre WebGL wrapper events report degradation without losing data or throwing', () => {
  const {adapter: a, map, statuses} = setup(); map.fire('style.load'); a.setContext(context); a.updateLayers({context, collections:{roads}});
  let prevented = false;
  map.fire('webglcontextlost', {originalEvent:{preventDefault() {prevented = true;}}});
  assert.equal(prevented, true); assert.equal(statuses.at(-1).state, 'webgl-error'); assert.equal(map.sources['fdr-roads'].data.features.length, 1);
  map.fire('webglcontextrestored', {originalEvent:{}}); assert.equal(statuses.at(-1).state, 'ready');
  a.dispose();
});

test('an empty source frame cannot mark deferred full roads ready before the blob is submitted', async () => {
  const container = {dataset:{}};
  const a = createMap({container,maplibre:library});
  let lastPartLoaded=false;
  const map = MapFake.last; map.isSourceLoaded = id => id!=='fdr-roads-part-1' || lastPartLoaded;
  map.fire('style.load'); await a.ready; a.setContext(context);
  const full = {...roads,features:Array.from({length:10000},(_,i)=>({...roads.features[0],properties:{edge_id:String(i)}}))};
  a.updateLayers({context,collections:{roads:full}});
  map.fire('render');
  assert.equal(container.dataset.roadsState,'preparing');
  assert.equal(container.dataset.roadsReadyMs,undefined);
  for(let i=0;i<200 && typeof map.sources['fdr-roads'].data!=='string';i++) await new Promise(resolve=>setTimeout(resolve,5));
  assert.match(map.sources['fdr-roads'].data,/^blob:/);
  assert.equal(container.dataset.roadsState,'loading');
  map.fire('render');
  assert.equal(container.dataset.roadsState,'loading','the first source alone cannot make the full snapshot ready');
  assert.equal(container.dataset.roadsReadyMs,undefined);
  lastPartLoaded=true;map.fire('render');
  assert.equal(container.dataset.roadsState,'ready');
  assert.equal(container.dataset.roadsFeatures,'10000');
  assert.equal(container.dataset.roadsParts,'2');
  assert.ok(Number(container.dataset.roadsReadyMs)>=0);
  a.clearLayers(['roads']);
  assert.equal(container.dataset.roadsState,'empty');
  assert.equal(container.dataset.roadsFeatures,'0');
  assert.equal(container.dataset.roadsParts,'0');
  a.dispose();
});


test('large road sources share visibility and remain available after replacing the style', async () => {
  const {adapter: a, map} = setup();
  const eu = {pack: 'eu', graphVersion: 'eu-v1', generation: 1};
  const collection = {...roads, graph_version: eu.graphVersion, data_pack: eu.pack,
    features: Array.from({length: 10000}, (_, i) => ({...roads.features[0], properties: {edge_id: String(i + 1)}}))};
  map.fire('style.load');
  a.setContext(eu);
  const loaded = new Promise(resolve => {
    const off = a.subscribe(state => {
      if (state.roads.count === collection.features.length) {
        off();
        resolve();
      }
    });
  });
  assert.equal(a.updateLayers({context: eu, collections: {roads: collection}}), true);
  await loaded;
  const part = 'fdr-roads-part-1';
  const layerId = part + '-line';
  assert.match(map.getSource(part).data, /^blob:/);
  map.layers['fdr-basemap']={id:'fdr-basemap',layout:{visibility:'visible'}};
  a.setLayerVisibility('basemap',false);
  assert.equal(map.getLayer('fdr-basemap').layout.visibility,'none');
  assert.equal(map.getLayer(layerId).layout.visibility,'visible','road parts are project overlays, not basemap');
  a.setLayerVisibility('roads', false);
  assert.equal(map.getLayer(layerId).layout.visibility, 'none');
  a.retryBasemap();
  map.fire('style.load');
  assert.match(map.getSource(part).data, /^blob:/);
  assert.equal(map.getLayer(layerId).layout.visibility, 'none');
  a.setLayerVisibility('roads', true);
  assert.equal(map.getLayer(layerId).layout.visibility, 'visible');
  a.setContext({...eu, pack: 'other', generation: 2});
  assert.equal(map.getSource(part), undefined);
  assert.equal(map.getLayer(layerId), undefined);
  assert.deepEqual(map.getSource('fdr-roads').data.features, []);
  a.dispose();
});
