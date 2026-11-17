import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createMapController, installLayers, makeLoaders} from '../src/features/map/road-map.js';

const fixture = async name => JSON.parse(await readFile(new URL(`../../contracts/examples/${name}`, import.meta.url)));
const roads = await fixture('roads-preview.json');
const route = await fixture('route-comparison.json');
function setup(loaders) {
  const sources = {}, states = [];
  const map = {
    addSource(id, source) { sources[id] = {...source, setData(data) {this.data = data;}}; },
    getSource(id) {return sources[id];}, addLayer() {}, fitBounds() {},
  };
  installLayers(map);
  return {sources, states, controller: createMapController(map, loaders, state => states.push(state))};
}

test('W14 loading clears old layers immediately and empty roads skip route loading', async () => {
  let finish, calls = 0, pending = false;
  const view = setup({roads: () => pending ? new Promise(resolve => {finish = resolve;}) : roads,
    route: async () => {calls++; return route;}});
  await view.controller.reload();
  assert.equal(view.states.at(-1).state, 'ready');
  pending = true;
  const loading = view.controller.reload();
  assert.equal(view.states.at(-1).state, 'loading');
  assert.equal(view.sources.roads.data.features.length, 0);
  assert.equal(view.sources.route.data.features.length, 0);
  finish({...roads, features: []});
  await loading;
  assert.equal(view.states.at(-1).state, 'empty');
  assert.equal(calls, 1);
});

for (const failure of ['http', 'json', 'geometry']) test(`W14 ${failure} failure clears map and retry recovers through API adapter`, async () => {
  let broken = false, routeCalls = 0;
  const config = {mode: 'api', roadsUrl: 'https://test/roads', routeUrl: 'https://test/routes',
    request: {data_pack: 'dev-mini', origin_node_id: '1', destination_node_id: '6'}};
  const loaders = makeLoaders(config, async url => {
    if (url === config.routeUrl) {
      routeCalls++;
      return {ok: true, json: async () => structuredClone(route)};
    }
    assert.equal(url, config.roadsUrl);
    return {ok: !(broken && failure === 'http'), status: 503, json: async () => {
      if (broken && failure === 'json') throw new SyntaxError('truncated JSON');
      const next = structuredClone(roads);
      if (broken && failure === 'geometry') next.features[0].geometry.coordinates[0] = [999, 999];
      return next;
    }};
  });
  const view = setup(loaders);
  await view.controller.reload();
  broken = true;
  await view.controller.reload();
  assert.equal(view.states.at(-1).state, 'error');
  assert.equal(view.sources.roads.data.features.length, 0);
  assert.equal(view.sources.route.data.features.length, 0);
  assert.equal(routeCalls, 1);
  broken = false;
  await view.controller.reload();
  assert.equal(view.states.at(-1).state, 'ready');
  assert.equal(routeCalls, 2);
});

test('W14 disposed map ignores late network errors and cannot start another reload', async () => {
  let reject, signal, calls = 0;
  const view = setup({roads: value => {
    calls++; signal = value;
    return new Promise((_, fail) => {reject = fail;});
  }, route: async () => {throw new Error('unexpected route request');}});
  const loading = view.controller.reload();
  const count = view.states.length;
  view.controller.dispose();
  assert.equal(signal.aborted, true);
  reject(new Error('late network failure'));
  await loading;
  await view.controller.reload();
  assert.equal(view.states.length, count);
  assert.equal(calls, 1);
});
